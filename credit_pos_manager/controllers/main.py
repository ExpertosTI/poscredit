from odoo import http
from odoo.http import request


class CreditDashboardController(http.Controller):
    @http.route('/credit_pos_manager/dashboard_data', type='json', auth='user')
    def credit_dashboard_data(self):
        return request.env['credit.account'].get_dashboard_data()
