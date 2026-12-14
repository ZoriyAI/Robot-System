import { decodeProfile, GARAGE_STORAGE_KEY } from "./garage-economy.mjs";
import { normalizeCampaign } from "./campaign.mjs";

const DB = "dock17-player";
const STORE = "player";
const KEY = "current";

function configured(raw, legacy) {
    if (raw !== undefined && (raw === null || typeof raw !== "object" || !Object.hasOwn(raw, "garage"))) {
        return {...decodeProfile(legacy), status:"invalid", issues:["invalid-envelope"],
            writable:false, campaign:normalizeCampaign(null)};
    }
    const profile = decodeProfile(raw === undefined ? legacy : raw.garage);
    if (raw !== undefined && profile.status === "new") {
        return {...profile, status:"invalid", issues:["missing-garage"], writable:false, campaign:normalizeCampaign(raw.campaign)};
    }
    return {...profile, campaign:normalizeCampaign(raw?.campaign)};
}

export function createPlayerStore() {
    let legacy = null;
    try { legacy = localStorage.getItem(GARAGE_STORAGE_KEY); } catch { /* Existing browser policy. */ }
    let database = null;
    const opened = new Promise((resolve, reject) => {
        if (!globalThis.indexedDB) return reject(new Error("Storage unavailable"));
        const request = indexedDB.open(DB, 1);
        request.onupgradeneeded = () => request.result.createObjectStore(STORE);
        request.onerror = () => reject(request.error);
        request.onblocked = () => reject(new Error("Storage blocked"));
        request.onsuccess = () => {
            database = request.result;
            database.onversionchange = () => database.close();
            resolve(database);
        };
    });
    opened.catch(() => {});

    async function read(operation) {
        const db = await opened;
        return new Promise((resolve, reject) => {
            const tx = db.transaction(STORE, operation ? "readwrite" : "readonly");
            const store = tx.objectStore(STORE);
            const request = store.get(KEY);
            let value;
            let failed;
            request.onsuccess = () => {
                const current = configured(request.result, legacy);
                if (!operation) {
                    value = current;
                    return;
                }
                if (!current.writable) {
                    value = {ok:false, reason:"invalid-profile", snapshot:current};
                    return;
                }
                try {
                    const result = operation(current);
                    if (result.ok) {
                        const campaign = result.campaign ?? current.campaign;
                        store.put({garage:result.profile, campaign}, KEY);
                        value = {...result, snapshot:{...current, profile:result.profile, campaign}};
                    } else {
                        value = {...result, snapshot:current};
                    }
                } catch (error) {
                    failed = error;
                    tx.abort();
                }
            };
            tx.oncomplete = () => resolve(value);
            tx.onabort = () => reject(failed ?? tx.error ?? new Error("Storage transaction interrupted"));
            tx.onerror = () => reject(tx.error ?? new Error("Storage transaction failed"));
        });
    }

    return {
        initial: configured(undefined, legacy),
        getSnapshot: () => read(null),
        transact: (operation) => read(operation),
    };
}
