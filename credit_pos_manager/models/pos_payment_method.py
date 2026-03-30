from odoo import fields, models


class PosPaymentMethod(models.Model):
    _inherit = 'pos.payment.method'

    is_credit_payment = fields.Boolean(string='Usar como crédito')
    credit_installment_count = fields.Integer(string='Cuotas por defecto', default=4)
    credit_term_unit = fields.Selection([
        ('month', 'Mensual'),
        ('week', 'Semanal'),
    ], string='Periodicidad por defecto', default='month')
    credit_late_fee_rate = fields.Float(string='Mora % por cuota', default=0.0)
