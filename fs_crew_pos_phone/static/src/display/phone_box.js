import { patch } from "@web/core/utils/patch";
import { useState } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";
import { session } from "@web/session";
import { CustomerDisplay } from "@point_of_sale/customer_display/customer_display";

patch(CustomerDisplay.prototype, {
    setup() {
        super.setup(...arguments);
        this.phoneBox = useState({ digits: "", message: "", busy: false });
    },
    get showPhoneBox() {
        return Boolean(
            this.order.lines?.length && !this.order.finalized && !this.order.fsCrewCustomerName
        );
    },
    phoneKey(digit) {
        if (this.phoneBox.digits.length < 15) {
            this.phoneBox.digits += digit;
            this.phoneBox.message = "";
        }
    },
    phoneBack() {
        this.phoneBox.digits = this.phoneBox.digits.slice(0, -1);
        this.phoneBox.message = "";
    },
    async phoneSend() {
        if (this.phoneBox.busy || this.phoneBox.digits.length < 10) {
            this.phoneBox.message = "Please type all 10 digits.";
            return;
        }
        this.phoneBox.busy = true;
        try {
            const res = await rpc("/fs_crew_pos_phone/lookup", {
                config_id: session.config_id,
                device_uuid: session.device_uuid,
                access_token: session.access_token,
                phone: this.phoneBox.digits,
            });
            if (res.found) {
                this.phoneBox.digits = "";
                this.phoneBox.message = "";
            } else if (res.too_many) {
                this.phoneBox.message = "Too many tries. Please ask the cashier.";
            } else {
                this.phoneBox.message = "Not found. Please ask the cashier.";
            }
        } catch {
            this.phoneBox.message = "Could not check. Please ask the cashier.";
        } finally {
            this.phoneBox.busy = false;
        }
    },
});
