from odoo import _, fields, models
from odoo.exceptions import UserError


class PosOrder(models.Model):
    _inherit = 'pos.order'

    credit_account_id = fields.Many2one('credit.account', copy=False, readonly=True)
    has_credit_payment = fields.Boolean(compute='_compute_has_credit_payment')

    def _compute_has_credit_payment(self):
        for order in self:
            order.has_credit_payment = any(order.payment_ids.mapped('payment_method_id.is_credit_payment'))

    def _sync_credit_account_from_order(self):
        for order in self:
            if order.credit_account_id:
                continue
            if not order.payment_ids.filtered(lambda payment: payment.payment_method_id.is_credit_payment):
                continue
            if not order.partner_id:
                raise UserError(_('El pedido POS debe tener cliente para registrar crédito.'))
            invoice = order.account_move
            if not invoice:
                continue
            payment_method = order.payment_ids.filtered(lambda payment: payment.payment_method_id.is_credit_payment)[:1].payment_method_id
            credit_account = self.env['credit.account'].create({
                'partner_id': order.partner_id.id,
                'company_id': order.company_id.id,
                'invoice_id': invoice.id,
                'pos_order_id': order.id,
                'payment_method_id': payment_method.id,
                'user_id': order.user_id.id or self.env.user.id,
                'amount_total': invoice.amount_total,
                'start_date': invoice.invoice_date or fields.Date.context_today(self),
                'first_due_date': invoice.invoice_date_due or fields.Date.context_today(self),
                'installment_count': payment_method.credit_installment_count or 4,
                'term_unit': payment_method.credit_term_unit or 'month',
                'late_fee_rate': payment_method.credit_late_fee_rate or 0.0,
            })
            credit_account.action_confirm()
            order.credit_account_id = credit_account.id
            invoice.credit_account_id = credit_account.id

    def action_pos_order_invoice(self):
        result = super().action_pos_order_invoice()
        self._sync_credit_account_from_order()
        return result

    def _generate_pos_order_invoice(self):
        result = super()._generate_pos_order_invoice()
        self._sync_credit_account_from_order()
        return result
