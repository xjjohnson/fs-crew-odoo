/** @odoo-module **/
import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

class FsCrewUpdateBanner extends Component {
    static template = "fs_crew.UpdateBanner";
    static props = {};
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ state: "none", latest: "" });
        onWillStart(async () => {
            try {
                Object.assign(this.state, await this.orm.call("fs_crew.updater", "banner_state", []));
            } catch {
                this.state.state = "none";
            }
        });
    }
    get label() {
        if (this.state.state === "finish") {
            return "FS Crew update waiting: click to finish";
        }
        if (this.state.state === "restart") {
            return "FS Crew: restart Odoo to finish the update";
        }
        return `FS Crew ${this.state.latest} is available`;
    }
    open() {
        this.action.doAction("base_setup.action_general_configuration", {
            additionalContext: { module: "fs_crew" },
        });
    }
}

registry.category("systray").add("fs_crew.update_banner", { Component: FsCrewUpdateBanner }, { sequence: 5 });
