from odoo.tests import TransactionCase, tagged
from odoo.tests.common import freeze_time


@tagged('post_install', '-at_install')
class TestCreditFlow(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({
            'name': 'Cliente Crédito',
            'allow_credit_sales': True,
            'credit_limit_amount': 5000.0,
        })
        cls.journal = cls.env['account.journal'].search([
            ('type', 'in', ('bank', 'cash')),
            ('company_id', '=', cls.env.company.id),
        ], limit=1)

    def _create_credit(self, amount=300.0, installments=3, due_date='2026-01-15'):
        return self.env['credit.account'].create({
            'partner_id': self.partner.id,
            'company_id': self.env.company.id,
            'amount_total': amount,
            'installment_count': installments,
            'first_due_date': due_date,
        })

    def test_confirm_generates_installments(self):
        credit = self._create_credit()
        credit.action_confirm()
        self.assertEqual(len(credit.installment_ids), 3)
        self.assertEqual(sum(credit.installment_ids.mapped('amount_due')), 300.0)
        self.assertEqual(credit.state, 'active')

    def test_payment_marks_installment_paid(self):
        if not self.journal:
            self.skipTest('No hay diario bank/cash disponible para probar abonos.')
        credit = self._create_credit(amount=200.0, installments=2)
        credit.action_confirm()
        installment = credit.installment_ids.sorted('sequence')[0]
        self.env['credit.payment'].create({
            'account_id': credit.id,
            'installment_id': installment.id,
            'payment_date': '2026-01-10',
            'amount': installment.amount_due,
            'journal_id': self.journal.id,
        })
        installment.invalidate_recordset(['amount_paid', 'residual_amount', 'state'])
        credit.invalidate_recordset(['state'])
        self.assertEqual(installment.state, 'paid')
        self.assertEqual(credit.amount_paid, installment.amount_due)

    @freeze_time('2026-02-20')
    def test_overdue_status_is_computed(self):
        credit = self._create_credit(amount=100.0, installments=1, due_date='2026-01-15')
        credit.action_confirm()
        credit.action_refresh_status()
        self.assertEqual(credit.state, 'overdue')
        self.assertGreater(credit.days_overdue, 0)
