/** @odoo-module **/

import { Component, onMounted, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";

class CreditDashboard extends Component {
    static template = "credit_pos_manager.CreditDashboard";

    setup() {
        this.rpc = useService("rpc");
        this.action = useService("action");
        this.notification = useService("notification");
        this.state = useState({
            loading: true,
            refreshing: false,
            error: null,
            data: {
                metrics: {},
                overdue_accounts: [],
                recent_payments: [],
                currency_symbol: "$",
                currency_code: "USD",
            },
        });

        onWillStart(async () => {
            await this._loadDashboard();
        });

        onMounted(() => {
            this._triggerEntranceAnimations();
        });
    }

    // ── Data loading ──────────────────────────────────────────────────────────

    async _loadDashboard() {
        this.state.error = null;
        try {
            this.state.data = await this.rpc("/credit_pos_manager/dashboard_data", {});
        } catch (err) {
            this.state.error = err.message || _t("No se pudo cargar el dashboard.");
            this.notification.add(this.state.error, { type: "danger" });
        } finally {
            this.state.loading = false;
        }
    }

    async refresh() {
        if (this.state.refreshing) return;
        this.state.refreshing = true;
        await this._loadDashboard();
        this.state.refreshing = false;
        this._triggerEntranceAnimations();
        this.notification.add(_t("Dashboard actualizado"), { type: "success" });
    }

    // ── Animations ────────────────────────────────────────────────────────────

    _triggerEntranceAnimations() {
        requestAnimationFrame(() => {
            const cards = document.querySelectorAll(
                ".cd-metric-card, .cd-panel, .cd-timeline-item"
            );
            cards.forEach((el, i) => {
                el.style.animationDelay = `${i * 60}ms`;
                el.classList.remove("cd-animate-in");
                void el.offsetWidth; // reflow
                el.classList.add("cd-animate-in");
            });
            this._animateCounters();
        });
    }

    _animateCounters() {
        document.querySelectorAll("[data-counter]").forEach((el) => {
            const target = parseFloat(el.dataset.counter) || 0;
            const isFloat = el.dataset.counterFloat === "true";
            const duration = 900;
            const start = performance.now();
            const step = (now) => {
                const progress = Math.min((now - start) / duration, 1);
                const eased = 1 - Math.pow(1 - progress, 3);
                const current = target * eased;
                el.textContent = isFloat
                    ? this._fmt(current)
                    : Math.round(current).toLocaleString();
                if (progress < 1) requestAnimationFrame(step);
                else el.textContent = isFloat ? this._fmt(target) : Math.round(target).toLocaleString();
            };
            requestAnimationFrame(step);
        });
    }

    // ── Formatting ────────────────────────────────────────────────────────────

    _fmt(value) {
        const sym = this.state.data.currency_symbol || "$";
        return `${sym}\u00A0${(value || 0).toLocaleString(undefined, {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
        })}`;
    }

    formatMoney(value) { return this._fmt(value); }

    portfolioHealthPct() {
        const m = this.state.data.metrics;
        const total = (m.active_accounts || 0) + (m.overdue_accounts || 0);
        if (!total) return 100;
        return Math.round(((m.active_accounts || 0) / total) * 100);
    }

    overdueRisk() {
        const pct = this.portfolioHealthPct();
        if (pct >= 80) return "low";
        if (pct >= 50) return "medium";
        return "high";
    }

    // ── Navigation ────────────────────────────────────────────────────────────

    async openPortfolio() {
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: _t("Cartera de créditos"),
            res_model: "credit.account",
            view_mode: "kanban,list,form,graph,pivot",
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
        });
    }

    async openOverdue() {
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: _t("Créditos vencidos"),
            res_model: "credit.account",
            view_mode: "list,form",
            views: [[false, "list"], [false, "form"]],
            domain: [["state", "=", "overdue"]],
        });
    }

    async openPayments() {
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: _t("Abonos registrados"),
            res_model: "credit.payment",
            view_mode: "list,form",
            views: [[false, "list"], [false, "form"]],
        });
    }

    async openCredit(recordId) {
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: _t("Cuenta de crédito"),
            res_model: "credit.account",
            res_id: recordId,
            views: [[false, "form"]],
            view_mode: "form",
        });
    }

    async newCredit() {
        await this.action.doAction({
            type: "ir.actions.act_window",
            name: _t("Nuevo crédito"),
            res_model: "credit.account",
            views: [[false, "form"]],
            view_mode: "form",
            target: "new",
        });
    }
}

registry.category("actions").add("credit_pos_manager.dashboard", CreditDashboard);
