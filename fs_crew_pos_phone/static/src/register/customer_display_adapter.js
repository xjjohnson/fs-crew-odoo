import { patch } from "@web/core/utils/patch";
import { CustomerDisplayPosAdapter } from "@point_of_sale/app/customer_display/customer_display_adapter";

patch(CustomerDisplayPosAdapter.prototype, {
    formatOrderData(order) {
        super.formatOrderData(order);
        // Only the first name goes to the display, nothing else about the customer.
        this.data.fsCrewCustomerName = (order.getPartner()?.name || "").split(" ")[0];
    },
});
