# -*- coding: utf-8 -*-
from odoo import models, fields, api , _
from odoo.exceptions import ValidationError
from datetime import date
import logging
_logger = logging.getLogger(__name__)

class Order(models.Model):
    _inherit = "sale.order"
    _rec_name = "so_client"

    so_client = fields.Char(string="SO/Client",readonly=True, copy=False, index=True, compute='_so_client')
    date_order = fields.Datetime(
    string='Order Date',
    required=True,
    readonly=True,
    index=True,
    states={'draft': [('readonly', False)], 'sent': [('readonly', False)], 'sale': [('readonly', False)]},  # Added 'sale' state
    copy=False,
    default=fields.Datetime.now,
    help="Creation date of draft/sent orders,\nConfirmation date of confirmed orders."
    )
     
    state_fabrik = fields.Boolean(default=False)
    state_achat = fields.Boolean(default=False)
    nbre_ids = fields.One2many('purchase.order','nbre_id')
    state_f = fields.Boolean(default=False)
    
    def write(self, vals):
        rec = super(Order, self).write(vals)

        date_livraison, partner_id = vals.get('commitment_date'), vals.get('partner_id')
        task_updates = {'date_livraison': date_livraison} if date_livraison else {}
        task_updates.update({'partner_id': partner_id}) if partner_id else {}

        if task_updates:
            tasck_order = self.env['project.task'].search([('commande', '=', self.id)])
            tasck_order.write(task_updates)
        return rec
    
   
    
    def _so_client(self):
        for rec in self:
            rec.so_client = rec.name + (' / ' + rec.partner_id.name if rec.name and rec.partner_id.name else '')

    def _get_supplier_price(self, product, quantity, company=None):
        """
        Récupère le prix fournisseur depuis product.supplierinfo
        Retourne le prix et le fournisseur
        """
        company = company or self.env.company
        supplierinfo = self.env['product.supplierinfo'].search([
            ('product_tmpl_id', '=', product.product_tmpl_id.id),
            '|',
            ('company_id', '=', company.id),
            ('company_id', '=', False),
        ], order='sequence, min_qty', limit=1)
        
        if not supplierinfo:
            # Chercher aussi par product_id (variante)
            supplierinfo = self.env['product.supplierinfo'].search([
                ('product_id', '=', product.id),
                '|',
                ('company_id', '=', company.id),
                ('company_id', '=', False),
            ], order='sequence, min_qty', limit=1)
        
        if supplierinfo:
            # Chercher le prix selon la quantité
            price = supplierinfo.price
            # Vérifier s'il y a des paliers de prix
            for pricelist in supplierinfo.search([
                ('product_tmpl_id', '=', product.product_tmpl_id.id),
                ('partner_id', '=', supplierinfo.partner_id.id),
                ('min_qty', '<=', quantity),
            ], order='min_qty desc', limit=1):
                price = pricelist.price
                break
            return price, supplierinfo.partner_id
        
        return product.standard_cost or product.list_price, False

    def action_confirm(self):
        nbre = []
        res = super(Order, self).action_confirm()
        
        for line in self.order_line:
            if line.product_template_id and line.product_template_id.route_ids:
                for route in line.product_template_id.route_ids:
                    if route.name in ('Produire', 'Réapprovisionner sur commande (MTO)'):
                        self.state_fabrik = True
                        
                if self.state_fabrik == True:
                    nomenclature = self.env['mrp.bom'].search([('product_tmpl_id', '=', line.product_template_id.id)], limit=1)
                    
                    if nomenclature and nomenclature.bom_line_ids:
                        # Dictionnaire pour regrouper par fournisseur
                        # Structure: {partner_id: [(product, qty, price, name), ...]}
                        supplier_products = {}
                        
                        for bom_line in nomenclature.bom_line_ids:
                            product = bom_line.product_id
                            qty_needed = line.product_uom_qty * bom_line.product_qty
                            
                            # Récupérer le prix et le fournisseur
                            price, supplier = self._get_supplier_price(product, qty_needed)
                            
                            if supplier:
                                supplier_id = supplier.id
                            elif product.seller_ids:
                                # Fallback sur le premier fournisseur
                                supplier_id = product.seller_ids[0].partner_id.id
                                # Récupérer le prix du fournisseur
                                price = product.seller_ids[0].price or product.standard_cost or product.list_price
                            else:
                                # Pas de fournisseur, on skip ce produit
                                _logger.warning(f"Produit {product.name} sans fournisseur - ignoré pour la création de PO")
                                continue
                            
                            # Regrouper par fournisseur
                            if supplier_id not in supplier_products:
                                supplier_products[supplier_id] = []
                            
                            supplier_products[supplier_id].append({
                                'product': product,
                                'qty': qty_needed,
                                'price': price,
                                'name': product.name,
                            })
                        
                        # Créer un PO par fournisseur
                        for supplier_id, products_data in supplier_products.items():
                            purchase_order = self.env['purchase.order'].create({
                                'partner_id': supplier_id,
                                'origin': self.name,
                                'project_client_tags': self.partner_id.id,
                            })
                            
                            nbre.append(purchase_order.id)
                            
                            # Créer les lignes de commande
                            for prod_data in products_data:
                                self.env['purchase.order.line'].create({
                                    'order_id': purchase_order.id,
                                    'product_id': prod_data['product'].id,
                                    'name': prod_data['name'],
                                    'product_qty': prod_data['qty'],
                                    'price_unit': prod_data['price'],
                                })
                            
                            _logger.info(f"PO {purchase_order.name} créé pour fournisseur {purchase_order.partner_id.name} avec {len(products_data)} ligne(s)")
        
        _logger.info(f"Total PO créés: {len(nbre)}")
        self.nbre_ids = nbre 
        return res
    
   
            
    def _get_purchase_orders(self):
        _logger.info('#########################') 
        _logger.info(self.nbre_ids) 
        _logger.info('TTTTTTTTTTTTTTTTTTTTTTTTT')  
        for order in self:
            if self.nbre_ids:
                if order.order_line.product_template_id and order.order_line.product_template_id.route_ids:
                    for route in order.order_line.product_template_id.route_ids:
                        if route.name in ('Produire','Réapprovisionner sur commande (MTO)'):
                            for line in order.order_line:
                                nomenclature = self.env['mrp.bom'].search([('product_tmpl_id','=', line.product_template_id.id)])
                                if nomenclature and nomenclature.bom_line_ids:
                                    for product in nomenclature.bom_line_ids:  
                                        if product.product_id.route_ids:
                                            for rout in product.product_id.route_ids:
                                                if rout.name in ('Acheter'):
                                                    self.state_f = True

                if self.state_f == True:
                    return self.nbre_ids

            else:
                return order.order_line.purchase_line_ids.order_id
        
            
    def action_view_purchase_orders(self):
        self.ensure_one()
        if not self.nbre_ids:
            purchase_order_ids = self._get_purchase_orders().ids  
            action = {
                'res_model': 'purchase.order',
                'type': 'ir.actions.act_window',
            }
            if len(purchase_order_ids) == 1:
                action.update({
                    'view_mode': 'form',
                    'res_id': purchase_order_ids[0],
                })
            else:
                action.update({
                    'name': _("Purchase Order generated from %s", self.name),
                    'domain': [('id', 'in', purchase_order_ids)],
                    'view_mode': 'tree,form',
                })
            return action
        else:
            purchase_order_ids = self.env['purchase.order'].search([('id','in',self.nbre_ids.ids)]).ids
            _logger.info('UUUUUUUUUUUUUUUUUU')
            _logger.info(purchase_order_ids)
            _logger.info('UUUUUUUUUUUUUUUUUU')
            action = {
                'res_model': 'purchase.order',
                'type': 'ir.actions.act_window',
            }
            if len(purchase_order_ids) == 1:
                action.update({
                    'view_mode': 'form',
                    'res_id': purchase_order_ids[0],
                })
            else:
                action.update({
                    'name': _("Purchase Order generated from %s", self.name),
                    'domain': [('id', 'in', purchase_order_ids)],
                    'view_mode': 'tree,form',
                })
            return action


class Task(models.Model):
    _inherit = "project.task"
    
    employe_id = fields.Many2many('hr.employee', string="Employes")
    date_livraison = fields.Datetime(string="Date de livraison")
    commande = fields.Many2one('sale.order',string='Commande')

    @api.onchange('commande') 
    def get_date_client(self):
        if self.commande:
            self.date_livraison, self.partner_id = self.commande.commitment_date, self.commande.partner_id
