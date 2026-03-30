from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    allow_credit_sales = fields.Boolean(string='Permitir crédito', default=True)
    credit_limit_amount = fields.Monetary(string='Límite de crédito', currency_field='currency_id')
    credit_account_ids = fields.One2many('credit.account', 'partner_id', string='Créditos')
    credit_account_count = fields.Integer(compute='_compute_credit_metrics')
    active_credit_balance = fields.Monetary(compute='_compute_credit_metrics', currency_field='currency_id')
    overdue_credit_balance = fields.Monetary(compute='_compute_credit_metrics', currency_field='currency_id')

    def _compute_credit_metrics(self):
        for partner in self:
            credits = partner.credit_account_ids.filtered(lambda account: account.state in ('active', 'overdue', 'paid'))
            partner.credit_account_count = len(credits)
            partner.active_credit_balance = sum(credits.filtered(lambda account: account.state in ('active', 'overdue')).mapped('amount_residual'))
            partner.overdue_credit_balance = sum(credits.filtered(lambda account: account.state == 'overdue').mapped('amount_overdue'))

    def action_open_credit_accounts(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Créditos',
            'res_model': 'credit.account',
            'view_mode': 'kanban,list,form,graph,pivot',
            'domain': [('partner_id', '=', self.id)],
            'context': {
                'default_partner_id': self.id,
                'default_company_id': self.company_id.id or self.env.company.id,
            },
        }
