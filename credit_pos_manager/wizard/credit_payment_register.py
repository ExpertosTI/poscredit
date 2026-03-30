from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.float_utils import float_compare


class CreditPaymentRegisterWizard(models.TransientModel):
    _name = 'credit.payment.register.wizard'
    _description = 'Registrar abono de crédito'

    account_id = fields.Many2one('credit.account', required=True, readonly=True)
    installment_id = fields.Many2one('credit.installment', required=True, domain="[('account_id', '=', account_id), ('state', '!=', 'paid')]")
    company_id = fields.Many2one('res.company', related='account_id.company_id', readonly=True)
    currency_id = fields.Many2one('res.currency', related='account_id.currency_id', readonly=True)
    payment_date = fields.Date(required=True, default=fields.Date.context_today)
    amount = fields.Monetary(required=True)
    journal_id = fields.Many2one('account.journal', required=True, domain="[('type', 'in', ('bank', 'cash')), ('company_id', '=', company_id)]")
    payment_ref = fields.Char()
    apply_on_invoice = fields.Boolean(string='Aplicar también a factura', default=True)
    note = fields.Text()

    @api.onchange('installment_id')
    def _onchange_installment_id(self):
        if self.installment_id:
            self.amount = self.installment_id.residual_amount

    @api.constrains('amount', 'installment_id')
    def _check_amount(self):
        for wizard in self:
            if float_compare(wizard.amount, 0.0, precision_rounding=wizard.currency_id.rounding or 0.01) <= 0:
                raise ValidationError(_('El abono debe ser mayor que cero.'))
            if wizard.installment_id and float_compare(
                wizard.amount,
                wizard.installment_id.residual_amount,
                precision_rounding=wizard.currency_id.rounding or 0.01,
            ) > 0:
                raise ValidationError(_('El abono no puede exceder el saldo pendiente de la cuota.'))

    def action_register_payment(self):
        self.ensure_one()
        if self.apply_on_invoice and self.account_id.invoice_id and self.account_id.invoice_id.state == 'posted':
            register = self.env['account.payment.register'].with_context(
                active_model='account.move',
                active_ids=self.account_id.invoice_id.ids,
            ).create({
                'payment_date': self.payment_date,
                'amount': self.amount,
                'journal_id': self.journal_id.id,
                'communication': self.payment_ref or self.account_id.name,
            })
            register.action_create_payments()
        payment = self.env['credit.payment'].create({
            'account_id': self.account_id.id,
            'installment_id': self.installment_id.id,
            'payment_date': self.payment_date,
            'amount': self.amount,
            'journal_id': self.journal_id.id,
            'payment_ref': self.payment_ref or self.account_id.name,
            'note': self.note,
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _('Crédito'),
            'res_model': 'credit.account',
            'view_mode': 'form',
            'res_id': payment.account_id.id,
        }
