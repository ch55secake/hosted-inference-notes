"""Paper 05: compute the spend ceiling from aggregate observations only."""
import json
from pathlib import Path


def main():
    full, fixed, structural = 2_120_968, 921_930, 768_316
    print("SWDE input reduction vs full:", f"{1-structural/full:.2%}")
    print("SWDE input reduction vs fixed:", f"{1-structural/fixed:.2%}")

    # (reference rows, matching records, agent dollars, probe dollars)
    accepted = [(26722, 26715, .1304, .0209), (3213, 3206, .1317, .0281),
                (1800, 1771, .0982, .0278)]
    rows, matched, displaced, successful = map(sum, zip(*accepted))
    probes = (54658*2 + 15255*10)/1e6
    print("Accepted lists:", matched, "of", rows, "matched;", f"{31738-matched} extra")
    print("All probes:", f"${probes:.4f}")
    print("Documents | baseline | replay | ceiling | saving")
    # Prices in table 3 are rounded to four decimals before computing ratios.
    for count, baseline, attempts in ((3, displaced, successful), (7, .9662, .1714),
                                      (13, 5.7786, probes), (43, 31.8089, probes)):
        replay = round(baseline - displaced + attempts, 4)
        print(count, f"${baseline:.4f}", f"${replay:.4f}",
              f"{displaced/baseline:.2%}", f"{1-replay/baseline:.2%}")

    print("Patch tokens eligible after two prior examples:", f"{18495/3107669:.2%}")
    results = json.loads((Path(__file__).parent/"folio/traffic.json").read_text())
    for name in ("code/image", "code/plain", "code/reload", "code/stress"):
        r = results[name]
        print(name, f"{1-r['bill']/r['base']:.2%}")


if __name__ == "__main__":
    main()
