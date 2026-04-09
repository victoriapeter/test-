# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
from collections import defaultdict
from datetime import datetime
from dateutil.relativedelta import relativedelta
from pytz import timezone

from markupsafe import escape, Markup
from werkzeug.urls import url_encode

from odoo import api, Command, fields, models, _
from odoo.osv import expression
from odoo.tools import format_amount, format_date, formatLang, groupby
from odoo.tools.float_utils import float_is_zero
from odoo.exceptions import UserError, ValidationError
from datetime import date
class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'
    
    project_client_tags = fields.Many2one('res.partner', string='Client')
    date_achat_today = fields.Date(string="Date achat journaliere",required=True,default=date.today())
    nbre_id = fields.Many2one('sale.order')
    #order_id = fields.Many2one('sale.order',compute='_compute_order_ref')
    #reference_client = fields.Char('Reference client',related='order_id.client_order_ref')

    # def _compute_order_ref(self):
    #     for po in self:
    #         order_id = self.env['sale.order'].search([('name','=',po.origin)])
    #         if order_id:
    #             self.order_id=order_id
    #         else:
    #             self.order_id=self.order_id
    
    # def action_create_invoice(self):
    #     """Create the invoice associated to the PO.
    #     """
    #     precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')

    #     # 1) Prepare invoice vals and clean-up the section lines
    #     invoice_vals_list = []
    #     sequence = 10
    #     for order in self:
    #         if order.invoice_status != 'to invoice':
    #             continue

    #         order = order.with_company(order.company_id)
    #         pending_section = None
    #         # Invoice values.
    #         invoice_vals = order._prepare_invoice()
    #         # Invoice line values (keep only necessary sections).
    #         for line in order.order_line:
    #             if line.display_type == 'line_section':
    #                 pending_section = line
    #                 continue
    #             if not float_is_zero(line.qty_to_invoice, precision_digits=precision):
    #                 if pending_section:
    #                     line_vals = pending_section._prepare_account_move_line()
    #                     line_vals.update({'sequence': sequence})
    #                     invoice_vals['invoice_line_ids'].append((0, 0, line_vals))
    #                     sequence += 1
    #                     pending_section = None
    #                 line_vals = line._prepare_account_move_line()
    #                 line_vals.update({'sequence': sequence})
    #                 invoice_vals['invoice_line_ids'].append((0, 0, line_vals))
    #                 sequence += 1
    #         invoice_vals_list.append(invoice_vals)

    #     #if not invoice_vals_list:
    #         #raise UserError(_('There is no invoiceable line. If a product has a control policy based on received quantity, please make sure that a quantity has been received.'))

    #     # 2) group by (company_id, partner_id, currency_id) for batch creation
    #     new_invoice_vals_list = []
    #     for grouping_keys, invoices in groupby(invoice_vals_list, key=lambda x: (x.get('company_id'), x.get('partner_id'), x.get('currency_id'))):
    #         origins = set()
    #         payment_refs = set()
    #         refs = set()
    #         ref_invoice_vals = None
    #         for invoice_vals in invoices:
    #             if not ref_invoice_vals:
    #                 ref_invoice_vals = invoice_vals
    #             else:
    #                 ref_invoice_vals['invoice_line_ids'] += invoice_vals['invoice_line_ids']
    #             origins.add(invoice_vals['invoice_origin'])
    #             payment_refs.add(invoice_vals['payment_reference'])
    #             refs.add(invoice_vals['ref'])
    #         ref_invoice_vals.update({
    #             'ref': ', '.join(refs)[:2000],
    #             'invoice_origin': ', '.join(origins),
    #             'payment_reference': len(payment_refs) == 1 and payment_refs.pop() or False,
    #         })
    #         new_invoice_vals_list.append(ref_invoice_vals)
    #     invoice_vals_list = new_invoice_vals_list

    #     # 3) Create invoices.
    #     moves = self.env['account.move']
    #     AccountMove = self.env['account.move'].with_context(default_move_type='in_invoice')
    #     for vals in invoice_vals_list:
    #         moves |= AccountMove.with_company(vals['company_id']).create(vals)

    #     # 4) Some moves might actually be refunds: convert them if the total amount is negative
    #     # We do this after the moves have been created since we need taxes, etc. to know if the total
    #     # is actually negative or not
    #     moves.filtered(lambda m: m.currency_id.round(m.amount_total) < 0).action_switch_move_type()

    #     return self.action_view_invoice(moves)

    @api.model
    def create(self, vals):
        # if vals.get('origin'):
        #     sale_order = self.env['sale.order'].search([('name', '=', vals.get('origin'))])
        #     if sale_order:
        #         vals['project_client_tags'] = sale_order.partner_id
        return super(PurchaseOrder, self).create(vals)

    def update_client_attach_po_so(self):
         pos = self.env['purchase.order'].search([])
         for po in pos:
            if po.origin:
                sale_order = self.env['sale.order'].search([('name', '=',po.origin)])
                if sale_order:
                    po.project_client_tags = sale_order.partner_id
    
    def delete_po_to_S00942(self):
        purchase = self.env['purchase.order'].sudo().search([('origin','=','S00942')])
        if purchase:
            for p in purchase:
                p.state='cancel'
                p.unlink()             
    # def action_view_picking(self):
    #     if self.name:
    #         stock = self.env['stock.picking'].search([('origin', '=',self.name)])
    #         if stock and stock.move_line_ids_without_package:
    #             lots = self.env['stock.production.lot'].search([('product_id', '=', stock.move_line_ids_without_package.product_id.id)])
    #             stock.move_line_ids_without_package.lot_name = lots.name
    #     return self._get_action_view_picking(self.picking_ids)
    
  
# class Production(models.Model):
#     _inherit = 'repair.order'
    
#     employe_id = fields.Many2one('hr.employee', string='Employer')
    
  
class Outils(models.Model):
    _inherit='repair.order'
    
    # @api.model
    # def create(self, vals):
        # if vals.get('origin'):
        #     lots = self.env['stock.production.lot'].search([('product_id', '=', vals.get('origin'))])
        #     sale_order = self.env['sale.order'].search([('name', '=', vals.get('origin'))])
        #     if sale_order:
        #         vals['project_client_tags'] = sale_order.partner_id
        # if vals.get('origin'):
        #     purchase_order = self.env['purchase.order'].search([('name', '=', vals.get('origin'))])
        #     if purchase_order:
        #         if vals.get('move_line_ids_without_package'):
        #               line_stock = self.env['stock.move.line'].search([('id', '=',vals.get('move_line_ids_without_package'))])
        #               if line_stock :
        #                   lots = self.env['stock.production.lot'].search([('product_id', '=', line_stock.product_id)])
        #                   line_stock.lot_name = lots.name
        # res = super(StockPicking, self).create(vals)
        # return res