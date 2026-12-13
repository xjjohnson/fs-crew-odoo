import { patch } from "@web/core/utils/patch";
import { PosStore } from "@point_of_sale/app/services/pos_store";

patch(PosStore.prototype, {
    async setup() {
        await super.setup(...arguments);
        this.data.connectWebSocket("FS_CREW_CUSTOMER_PHONE", this.fsCrewCustomerFromPhone.bind(this));
    },
    // The customer typed their number on the display. Put that customer on the open order,
    // unless the order is empty, finished, or the cashier already chose a customer.
    async fsCrewCustomerFromPhone({ partner_id }) {
        const order = this.getOrder();
        if (!order || order.finalized || !order.lines.length || order.getPartner()) {
            return;
        }
        if (!this.models["res.partner"].get(partner_id)) {
            await this.data.read("res.partner", [partner_id]);
        }
        const partner = this.models["res.partner"].get(partner_id);
        if (!partner || order.finalized || order.getPartner()) {
            return;
        }
        order.setPartner(partner);
        await this.updateRewards?.();
    },
});
