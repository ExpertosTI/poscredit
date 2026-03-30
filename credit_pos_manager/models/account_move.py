from odoo import _, fields, models
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'

    credit_account_id = fields.Many2one('credit.account', copy=False, readonly=True)
    credit_state = fields.Selection(related='credit_account_id.state', string='Estado crédito', readonly=True)
    is_credit_managed = fields.Boolean(compute='_compute_is_credit_managed')

    def _compute_is_credit_managed(self):
        for move in self:
            move.is_credit_managed = bool(move.credit_account_id)

    def action_create_credit_account(self):
        self.ensure_one()
        if self.move_type != 'out_invoice':
            raise UserError(_('Solo se pueden crear créditos desde facturas de cliente.'))
        if self.state != 'posted':
            raise UserError(_('La factura debe estar publicada para crear el crédito.'))
        if self.credit_account_id:
            return self.action_open_credit_account()
        if not self.partner_id:
            raise UserError(_('La factura debe tener un cliente.'))
        credit_account = self.env['credit.account'].create({
            'partner_id': self.partner_id.id,
            'company_id': self.company_id.id,
            'invoice_id': self.id,
            'user_id': self.invoice_user_id.id or self.env.user.id,
            'amount_total': self.amount_total,
            'start_date': self.invoice_date or fields.Date.context_today(self),
            'first_due_date': self.invoice_date_due or fields.Date.context_today(self),
        })
        credit_account.action_confirm()
        self.credit_account_id = credit_account.id
        return {
            'type': 'ir.actions.act_window',
            'name': _('Crédito'),
            'res_model': 'credit.account',
            'view_mode': 'form',
            'res_id': credit_account.id,
        }

    def action_open_credit_account(self):
        self.ensure_one()
        if not self.credit_account_id:
            raise UserError(_('Esta factura no tiene un crédito asociado.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Crédito'),
            'res_model': 'credit.account',
            'view_mode': 'form',
            'res_id': self.credit_account_id.id,
        }
