from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.float_utils import float_compare, float_is_zero


class CreditAccount(models.Model):
    _name = 'credit.account'
    _description = 'Cuenta de crédito'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc, id desc'
    _check_company_auto = True

    name = fields.Char(default='Nuevo', copy=False, readonly=True, tracking=True)
    active = fields.Boolean(default=True)
    color = fields.Integer()
    partner_id = fields.Many2one('res.partner', required=True, index=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', store=True, readonly=True)
    user_id = fields.Many2one('res.users', required=True, default=lambda self: self.env.user, tracking=True)
    invoice_id = fields.Many2one('account.move', copy=False, readonly=True, check_company=True)
    pos_order_id = fields.Many2one('pos.order', copy=False, readonly=True, check_company=True)
    payment_method_id = fields.Many2one('pos.payment.method', copy=False, readonly=True)
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('active', 'Activa'),
        ('overdue', 'Vencida'),
        ('paid', 'Pagada'),
        ('cancelled', 'Cancelada'),
    ], default='draft', tracking=True, index=True)
    start_date = fields.Date(required=True, default=fields.Date.context_today, tracking=True)
    first_due_date = fields.Date(required=True, default=lambda self: self._default_first_due_date(), tracking=True)
    installment_count = fields.Integer(required=True, default=4, tracking=True)
    term_unit = fields.Selection([
        ('month', 'Mensual'),
        ('week', 'Semanal'),
    ], required=True, default='month', tracking=True)
    late_fee_rate = fields.Float(default=0.0, tracking=True)
    amount_total = fields.Monetary(required=True, tracking=True)
    amount_paid = fields.Monetary(compute='_compute_amounts', store=True)
    late_fee_total = fields.Monetary(compute='_compute_amounts', store=True)
    amount_residual = fields.Monetary(compute='_compute_amounts', store=True)
    amount_overdue = fields.Monetary(compute='_compute_amounts', store=True)
    installment_amount = fields.Monetary(compute='_compute_installment_amount', store=True)
    next_due_date = fields.Date(compute='_compute_schedule_metrics', store=True)
    days_overdue = fields.Integer(compute='_compute_schedule_metrics', store=True)
    invoice_residual = fields.Monetary(related='invoice_id.amount_residual', readonly=True)
    note = fields.Text()
    installment_ids = fields.One2many('credit.installment', 'account_id', string='Cuotas')
    payment_ids = fields.One2many('credit.payment', 'account_id', string='Abonos')
    payment_count = fields.Integer(compute='_compute_counts')
    installment_line_count = fields.Integer(compute='_compute_counts')

    @api.model
    def _default_first_due_date(self):
        return fields.Date.to_string(fields.Date.to_date(fields.Date.context_today(self)) + relativedelta(months=1))

    @api.depends('amount_total', 'installment_count', 'currency_id')
    def _compute_installment_amount(self):
        for record in self:
            if record.installment_count > 0:
                record.installment_amount = record.currency_id.round(record.amount_total / record.installment_count)
            else:
                record.installment_amount = 0.0

    @api.depends('payment_ids.amount', 'payment_ids.state', 'installment_ids.late_fee_due', 'installment_ids.residual_amount', 'installment_ids.state')
    def _compute_amounts(self):
        for record in self:
            posted_payments = record.payment_ids.filtered(lambda payment: payment.state == 'posted')
            record.amount_paid = sum(posted_payments.mapped('amount'))
            record.late_fee_total = sum(record.installment_ids.mapped('late_fee_due'))
            record.amount_overdue = sum(
                line.residual_amount + line.late_fee_due
                for line in record.installment_ids
                if line.state == 'overdue'
            )
            total_due = record.amount_total + record.late_fee_total
            record.amount_residual = max(total_due - record.amount_paid, 0.0)

    @api.depends('installment_ids.due_date', 'installment_ids.state', 'installment_ids.residual_amount', 'installment_ids.days_overdue')
    def _compute_schedule_metrics(self):
        for record in self:
            open_lines = record.installment_ids.filtered(lambda line: line.state != 'paid')
            if open_lines:
                record.next_due_date = min(open_lines.mapped('due_date'))
                record.days_overdue = max(open_lines.mapped('days_overdue'))
            else:
                record.next_due_date = False
                record.days_overdue = 0

    def _compute_counts(self):
        for record in self:
            record.payment_count = len(record.payment_ids)
            record.installment_line_count = len(record.installment_ids)

    @api.constrains('installment_count')
    def _check_installment_count(self):
        for record in self:
            if record.installment_count <= 0:
                raise ValidationError(_('La cantidad de cuotas debe ser mayor que cero.'))

    @api.constrains('amount_total')
    def _check_amount_total(self):
        for record in self:
            if float_compare(record.amount_total, 0.0, precision_rounding=record.currency_id.rounding or 0.01) <= 0:
                raise ValidationError(_('El monto total del crédito debe ser mayor que cero.'))

    @api.constrains('late_fee_rate')
    def _check_late_fee_rate(self):
        for record in self:
            if record.late_fee_rate < 0:
                raise ValidationError(_('La tasa de mora no puede ser negativa.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Nuevo') == 'Nuevo':
                vals['name'] = self.env['ir.sequence'].next_by_code('credit.account') or 'Nuevo'
        records = super().create(vals_list)
        records._refresh_status()
        return records

    def write(self, vals):
        result = super().write(vals)
        tracked_fields = {'amount_total', 'installment_count', 'term_unit', 'late_fee_rate', 'first_due_date'}
        if tracked_fields.intersection(vals):
            for record in self.filtered(lambda account: account.state != 'cancelled'):
                if record.installment_ids and not record.payment_ids:
                    record._generate_installments(force=True)
        self._refresh_status()
        return result

    def _check_partner_credit_policy(self):
        for record in self:
            if not record.partner_id.allow_credit_sales:
                raise UserError(_('El cliente %s no tiene habilitado crédito.') % record.partner_id.display_name)
            if record.partner_id.credit_limit_amount:
                current_exposure = sum(
                    record.partner_id.credit_account_ids.filtered(
                        lambda account: account.id != record.id and account.state in ('active', 'overdue')
                    ).mapped('amount_residual')
                )
                projected = current_exposure + record.amount_total
                if float_compare(
                    projected,
                    record.partner_id.credit_limit_amount,
                    precision_rounding=record.currency_id.rounding,
                ) > 0:
                    raise UserError(
                        _('El cliente excede su límite de crédito. Exposición proyectada: %(projected).2f / Límite: %(limit).2f') % {
                            'projected': projected,
                            'limit': record.partner_id.credit_limit_amount,
                        }
                    )

    def _split_amounts(self, total_amount, count, currency):
        rounded_amounts = []
        base_amount = currency.round(total_amount / count)
        for _index in range(max(count - 1, 0)):
            rounded_amounts.append(base_amount)
        remaining = currency.round(total_amount - sum(rounded_amounts))
        rounded_amounts.append(remaining)
        return rounded_amounts

    def _generate_installments(self, force=False):
        for record in self:
            if record.payment_ids and force:
                raise UserError(_('No puedes regenerar cuotas cuando ya existen abonos registrados.'))
            if record.payment_ids:
                continue
            if force and record.installment_ids:
                record.installment_ids.unlink()
            elif record.installment_ids:
                continue
            amounts = record._split_amounts(record.amount_total, record.installment_count, record.currency_id)
            due_date = fields.Date.to_date(record.first_due_date)
            lines_vals = []
            for index, amount in enumerate(amounts, start=1):
                line_due_date = due_date + (relativedelta(months=index - 1) if record.term_unit == 'month' else timedelta(weeks=index - 1))
                lines_vals.append({
                    'account_id': record.id,
                    'sequence': index,
                    'due_date': fields.Date.to_string(line_due_date),
                    'principal_amount': amount,
                    'amount_due': amount,
                })
            self.env['credit.installment'].create(lines_vals)
        self._refresh_status()

    def _next_open_installment(self):
        self.ensure_one()
        return self.installment_ids.filtered(lambda line: line.state != 'paid').sorted(lambda line: (line.due_date or fields.Date.today(), line.sequence))[:1]

    def _refresh_status(self):
        for record in self:
            if record.state == 'cancelled':
                continue
            record.installment_ids._refresh_status()
            if not record.installment_ids:
                record.state = 'draft'
                continue
            total_paid = sum(record.payment_ids.filtered(lambda payment: payment.state == 'posted').mapped('amount'))
            total_late_fee = sum(record.installment_ids.mapped('late_fee_due'))
            residual_total = max(record.amount_total + total_late_fee - total_paid, 0.0)
            if float_is_zero(residual_total, precision_rounding=record.currency_id.rounding):
                record.state = 'paid'
            elif any(line.state == 'overdue' for line in record.installment_ids):
                record.state = 'overdue'
            else:
                record.state = 'active'

    def action_confirm(self):
        self._check_partner_credit_policy()
        self._generate_installments(force=True)
        self._refresh_status()
        return True

    def action_cancel_credit(self):
        for record in self:
            if record.payment_ids:
                raise UserError(_('No puedes cancelar un crédito que ya tiene abonos registrados.'))
            record.state = 'cancelled'
        return True

    def action_refresh_status(self):
        self._refresh_status()
        return True

    def action_print_statement(self):
        self.ensure_one()
        return self.env.ref('credit_pos_manager.action_report_credit_account_statement').report_action(self)

    def action_register_payment(self):
        self.ensure_one()
        installment = self._next_open_installment()
        if not installment:
            raise UserError(_('No hay cuotas pendientes para registrar abonos.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Registrar abono'),
            'res_model': 'credit.payment.register.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_account_id': self.id,
                'default_installment_id': installment.id,
                'default_amount': installment.residual_amount,
            },
        }

    def action_open_installments(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Cuotas'),
            'res_model': 'credit.installment',
            'view_mode': 'list,form',
            'domain': [('account_id', '=', self.id)],
            'context': {'default_account_id': self.id},
        }

    def action_open_payments(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Abonos'),
            'res_model': 'credit.payment',
            'view_mode': 'list,form',
            'domain': [('account_id', '=', self.id)],
            'context': {
                'default_account_id': self.id,
                'default_installment_id': self._next_open_installment().id if self._next_open_installment() else False,
            },
        }

    def action_open_invoice(self):
        self.ensure_one()
        if not self.invoice_id:
            raise UserError(_('Este crédito no está vinculado a una factura.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Factura'),
            'res_model': 'account.move',
            'view_mode': 'form',
            'res_id': self.invoice_id.id,
        }

    def action_open_pos_order(self):
        self.ensure_one()
        if not self.pos_order_id:
            raise UserError(_('Este crédito no está vinculado a un pedido POS.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Pedido POS'),
            'res_model': 'pos.order',
            'view_mode': 'form',
            'res_id': self.pos_order_id.id,
        }

    @api.model
    def cron_refresh_credit_accounts(self):
        accounts = self.search([('state', 'in', ['active', 'overdue'])])
        accounts._refresh_status()
        model_id = self.env['ir.model']._get_id('credit.account')
        activity_type = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        today = fields.Date.context_today(self)
        if not activity_type:
            return True
        for account in accounts.filtered(lambda credit: credit.state == 'overdue'):
            activity_exists = self.env['mail.activity'].search_count([
                ('res_model_id', '=', model_id),
                ('res_id', '=', account.id),
                ('activity_type_id', '=', activity_type.id),
                ('date_deadline', '=', today),
            ])
            if not activity_exists:
                account.activity_schedule(
                    activity_type.id,
                    date_deadline=today,
                    summary=_('Seguimiento de crédito vencido'),
                    note=_('El crédito %(credit)s de %(partner)s tiene atraso de %(days)s días.') % {
                        'credit': account.name,
                        'partner': account.partner_id.display_name,
                        'days': account.days_overdue,
                    },
                    user_id=account.user_id.id,
                )
        return True

    @api.model
    def get_dashboard_data(self):
        accounts = self.search([])
        payments = self.env['credit.payment'].search([('state', '=', 'posted')])
        today = fields.Date.to_date(fields.Date.context_today(self))
        month_start = today.replace(day=1)
        overdue_accounts = self.search([('state', '=', 'overdue')], limit=6, order='days_overdue desc, amount_residual desc')
        recent_payments = self.env['credit.payment'].search([('state', '=', 'posted')], limit=6, order='payment_date desc, id desc')
        monthly_payments = payments.filtered(lambda payment: payment.payment_date and fields.Date.to_date(payment.payment_date) >= month_start)
        company_currency = self.env.company.currency_id
        return {
            'currency_code': company_currency.name,
            'currency_symbol': company_currency.symbol,
            'metrics': {
                'active_accounts': self.search_count([('state', '=', 'active')]),
                'overdue_accounts': self.search_count([('state', '=', 'overdue')]),
                'portfolio_balance': sum(accounts.filtered(lambda account: account.state in ('active', 'overdue')).mapped('amount_residual')),
                'collected_this_month': sum(monthly_payments.mapped('amount')),
            },
            'overdue_accounts': [
                {
                    'id': account.id,
                    'name': account.name,
                    'partner_name': account.partner_id.display_name,
                    'amount_overdue': account.amount_overdue,
                    'days_overdue': account.days_overdue,
                    'next_due_date': fields.Date.to_string(account.next_due_date) if account.next_due_date else False,
                    'state': account.state,
                }
                for account in overdue_accounts
            ],
            'recent_payments': [
                {
                    'id': payment.id,
                    'account_id': payment.account_id.id,
                    'account_name': payment.account_id.name,
                    'partner_name': payment.partner_id.display_name,
                    'amount': payment.amount,
                    'payment_date': fields.Date.to_string(payment.payment_date) if payment.payment_date else False,
                }
                for payment in recent_payments
            ],
        }

    def get_report_installments(self):
        self.ensure_one()
        return self.installment_ids.sorted(lambda line: (line.due_date or fields.Date.today(), line.sequence))

    def get_report_payments(self):
        self.ensure_one()
        return self.payment_ids.filtered(lambda payment: payment.state == 'posted').sorted(
            lambda payment: (payment.payment_date or fields.Date.today(), payment.id)
        )

    def get_state_label(self):
        self.ensure_one()
        return dict(self._fields['state'].selection).get(self.state)


class CreditInstallment(models.Model):
    _name = 'credit.installment'
    _description = 'Cuota de crédito'
    _order = 'due_date asc, sequence asc, id asc'
    _check_company_auto = True

    name = fields.Char(compute='_compute_name', store=True)
    account_id = fields.Many2one('credit.account', required=True, ondelete='cascade', index=True, check_company=True)
    company_id = fields.Many2one('res.company', related='account_id.company_id', store=True, readonly=True)
    currency_id = fields.Many2one('res.currency', related='account_id.currency_id', store=True, readonly=True)
    partner_id = fields.Many2one('res.partner', related='account_id.partner_id', store=True, readonly=True)
    sequence = fields.Integer(default=1, required=True)
    due_date = fields.Date(required=True, index=True)
    principal_amount = fields.Monetary(required=True)
    amount_due = fields.Monetary(required=True)
    amount_paid = fields.Monetary(compute='_compute_paid_amount', store=True)
    late_fee_due = fields.Monetary(default=0.0)
    residual_amount = fields.Monetary(compute='_compute_paid_amount', store=True)
    days_overdue = fields.Integer(default=0)
    state = fields.Selection([
        ('pending', 'Pendiente'),
        ('partial', 'Parcial'),
        ('overdue', 'Vencida'),
        ('paid', 'Pagada'),
    ], default='pending', index=True)
    payment_ids = fields.One2many('credit.payment', 'installment_id', string='Abonos')

    @api.depends('account_id.name', 'sequence')
    def _compute_name(self):
        for record in self:
            record.name = '%s - %s' % (record.account_id.name or _('Crédito'), record.sequence)

    @api.depends('payment_ids.amount', 'payment_ids.state', 'amount_due')
    def _compute_paid_amount(self):
        for record in self:
            posted_payments = record.payment_ids.filtered(lambda payment: payment.state == 'posted')
            record.amount_paid = sum(posted_payments.mapped('amount'))
            record.residual_amount = max(record.amount_due - record.amount_paid, 0.0)

    @api.constrains('amount_due', 'principal_amount')
    def _check_amounts(self):
        for record in self:
            if record.amount_due <= 0 or record.principal_amount <= 0:
                raise ValidationError(_('Las cuotas deben tener montos positivos.'))

    def _refresh_status(self):
        today = fields.Date.to_date(fields.Date.context_today(self))
        for record in self:
            values = {'days_overdue': 0, 'late_fee_due': 0.0}
            if float_is_zero(record.residual_amount, precision_rounding=record.currency_id.rounding):
                values['state'] = 'paid'
            else:
                if record.due_date and fields.Date.to_date(record.due_date) < today:
                    values['days_overdue'] = (today - fields.Date.to_date(record.due_date)).days
                    values['late_fee_due'] = record.currency_id.round(record.residual_amount * (record.account_id.late_fee_rate / 100.0))
                    values['state'] = 'overdue'
                elif record.amount_paid:
                    values['state'] = 'partial'
                else:
                    values['state'] = 'pending'
            super(CreditInstallment, record).write(values)

    def get_state_label(self):
        self.ensure_one()
        return dict(self._fields['state'].selection).get(self.state)


class CreditPayment(models.Model):
    _name = 'credit.payment'
    _description = 'Abono de crédito'
    _order = 'payment_date desc, id desc'
    _check_company_auto = True

    account_id = fields.Many2one('credit.account', required=True, ondelete='cascade', index=True, check_company=True)
    installment_id = fields.Many2one('credit.installment', required=True, ondelete='restrict', domain="[('account_id', '=', account_id)]", check_company=True)
    company_id = fields.Many2one('res.company', related='account_id.company_id', store=True, readonly=True)
    currency_id = fields.Many2one('res.currency', related='account_id.currency_id', store=True, readonly=True)
    partner_id = fields.Many2one('res.partner', related='account_id.partner_id', store=True, readonly=True)
    invoice_id = fields.Many2one('account.move', related='account_id.invoice_id', store=True, readonly=True)
    payment_date = fields.Date(required=True, default=fields.Date.context_today, index=True)
    amount = fields.Monetary(required=True)
    journal_id = fields.Many2one('account.journal', required=True, domain="[('type', 'in', ('bank', 'cash')), ('company_id', '=', company_id)]")
    payment_ref = fields.Char()
    account_payment_id = fields.Many2one('account.payment', copy=False, readonly=True)
    state = fields.Selection([
        ('posted', 'Registrado'),
        ('cancelled', 'Cancelado'),
    ], default='posted', required=True, index=True)
    note = fields.Text()

    @api.constrains('amount')
    def _check_amount(self):
        for record in self:
            if float_compare(record.amount, 0.0, precision_rounding=record.currency_id.rounding or 0.01) <= 0:
                raise ValidationError(_('El monto del abono debe ser mayor que cero.'))

    @api.constrains('installment_id', 'account_id')
    def _check_installment_account(self):
        for record in self:
            if record.installment_id.account_id != record.account_id:
                raise ValidationError(_('La cuota seleccionada no pertenece a la cuenta de crédito.'))

    @api.constrains('amount', 'installment_id', 'state')
    def _check_overpayment(self):
        for record in self.filtered(lambda payment: payment.state == 'posted'):
            precision = record.currency_id.rounding or 0.01
            other_payments = record.installment_id.payment_ids.filtered(lambda payment: payment.id != record.id and payment.state == 'posted')
            outstanding = record.installment_id.amount_due - sum(other_payments.mapped('amount'))
            if float_compare(record.amount, outstanding, precision_rounding=precision) > 0:
                raise ValidationError(_('El abono no puede exceder el saldo pendiente de la cuota.'))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._sync_credit_status()
        return records

    def write(self, vals):
        result = super().write(vals)
        self._sync_credit_status()
        return result

    def unlink(self):
        accounts = self.mapped('account_id')
        installments = self.mapped('installment_id')
        result = super().unlink()
        installments._refresh_status()
        accounts._refresh_status()
        return result

    def _sync_credit_status(self):
        installments = self.mapped('installment_id')
        accounts = self.mapped('account_id')
        installments._refresh_status()
        accounts._refresh_status()

    def action_print_receipt(self):
        self.ensure_one()
        return self.env.ref('credit_pos_manager.action_report_credit_payment_receipt').report_action(self)
