import 'styles/looplink.css';
import 'base/common';

import Alpine from 'alpinejs';

/**
 * Alpine component for the campaign builder offer form.
 *
 * @param {Object} schemas - Offer type schema map from the server.
 *   Shape: { [offerType: string]: { [paramName: string]: inputType } }
 *   e.g. { "percent_discount": { "percent": "number", "label": "text" } }
 *
 * Registered via Alpine.data() so it can be used as:
 *   <div x-data="offerForm(offerSchemasJson)">
 */
function offerForm(schemas) {
    if (!schemas || Object.keys(schemas).length === 0) {
        console.warn('[offerForm] No offer schemas provided — check that offer_schemas_json is passed correctly from the template.');
    }

    return {
        schemas,
        offerType: Object.keys(schemas)[0] || '',
        paramValues: {},

        /**
         * Returns the field definitions for the currently selected offer type.
         * Each entry is { name, inputType } derived from the schema.
         */
        get fields() {
            const schema = this.schemas[this.offerType] || {};
            return Object.entries(schema).map(([name, inputType]) => ({ name, inputType }));
        },

        init() {
            // Reset param values whenever the offer type changes
            // to avoid carrying over stale values from the previous type.
            this.$watch('offerType', () => {
                this.paramValues = {};
            });
        },
    };
}

Alpine.data('offerForm', offerForm);
Alpine.start();

