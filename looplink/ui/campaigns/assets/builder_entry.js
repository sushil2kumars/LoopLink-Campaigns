import 'styles/looplink.css';
import 'base/common';

import Alpine from 'alpinejs';

function offerForm(schemas) {
    return {
        schemas,
        offerType: Object.keys(schemas)[0] || '',
        paramValues: {},

        get fields() {
            const schema = this.schemas[this.offerType] || {};
            return Object.entries(schema).map(([name, inputType]) => ({ name, inputType }));
        },

        init() {
            this.$watch('offerType', () => {
                this.paramValues = {};
            });
        },
    };
}

Alpine.data('offerForm', offerForm);
Alpine.start();
