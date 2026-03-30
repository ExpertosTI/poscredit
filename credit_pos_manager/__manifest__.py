{
    'name': 'POS Credit Manager',
    'version': '18.0.1.0.0',
    'summary': 'Créditos para POS con cuotas, abonos, mora y dashboard',
    'description': """
POS Credit Manager
==================

Gestiona ventas a crédito desde Punto de Venta y facturación:
- cuentas de crédito por cliente
- calendario de cuotas
- registro de abonos
- control de mora y alertas
- panel visual con métricas
    """,
    'category': 'Point of Sale',
    'author': 'Cascade',
    'license': 'LGPL-3',
    'depends': ['account', 'mail', 'point_of_sale', 'web'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'data/cron.xml',
        'report/credit_reports.xml',
        'views/credit_account_views.xml',
        'views/partner_views.xml',
        'views/account_move_views.xml',
        'views/pos_credit_setup_views.xml',
        'views/credit_dashboard_views.xml',
        'wizard/credit_payment_register_views.xml',
    ],
    'demo': [
        'demo/credit_demo.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'credit_pos_manager/static/src/js/credit_dashboard.js',
            'credit_pos_manager/static/src/xml/credit_dashboard.xml',
            'credit_pos_manager/static/src/scss/credit_dashboard.scss',
        ],
    },
    'application': True,
    'installable': True,
}
