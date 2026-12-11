# Robot-System weekly status

[Русский](status.ru.md) · [What these measures mean](../docs/PROBLEM-DRIVEN.md)

**Baseline · December 11, 2026.** The numbers below describe specific project observations. New independent launch reports can be shared without including private notebook contents or credentials.

| Check | Observed result | What remains to measure |
| --- | --- | --- |
| Independent first run | [Reporting is open](https://github.com/ZoriyAI/Robot-System/discussions/86) | Collect Ubuntu and Fedora results from a fresh Studio launch and a Robot X reopen |
| Robot X cold recovery | Nine TCG boots in the slow-storage suite. Cold readback and rejected writes are checked in that suite | Repeat on accepted external environments |
| Training recovery | One intentionally interrupted JSONL run resumed at step 8 to the same final files | More datasets and independent hosts |
| Forbidden model operations | Movement, emergency stop and reset-stop cases are exercised by the operation policy test | Keep the result scoped to the named virtual cases |
| Independent rented-VM Model Server and native VMware | No accepted independent receipt recorded | Complete the external check procedure |

[Robot X receipt](../docs/ROBOT-X-STORAGE-RESULTS.json) · [Training receipt](../docs/SFT-RESULTS.json) · [Model operation policy](../docs/ROBOT-AGENTS.en.md#model-operation-policy) · [How to submit verification](../docs/RELEASING.en.md#external-verification)

The next review focuses on first-run problems. Compare the Studio host report with the actual VM result and collect the first independent attempts. Track [Ubuntu TCG startup diagnosis #37](https://github.com/ZoriyAI/Robot-System/issues/37), [external reproductions #33](https://github.com/ZoriyAI/Robot-System/issues/33) and [benchmark methodology #22](https://github.com/ZoriyAI/Robot-System/issues/22).
