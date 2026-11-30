"""Command line entry point.

    python -m wrap generate      write fresh synthetic CSVs to data/
    python -m wrap run           run the pipeline and print a summary
    python -m wrap export        write web_data/wrap.json for the dashboard
    python -m wrap closeout      add last week's synthetic close-out (weekly job)
"""

from __future__ import annotations

import argparse
from datetime import date

from wrap import generate, pipeline


def main() -> None:
    parser = argparse.ArgumentParser(prog="wrap", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate", help="write synthetic input CSVs")
    g.add_argument("--out", default="data")
    g.add_argument("--seed", type=int, default=generate.SEED)

    sub.add_parser("run", help="run the pipeline and print a summary")
    sub.add_parser("export", help="write web_data/wrap.json for the dashboard")
    co = sub.add_parser("closeout", help="add the synthetic campaign that ended last Sunday")
    co.add_argument("--date", type=date.fromisoformat, default=date.today(),
                    help="pretend today is this date (YYYY-MM-DD)")

    args = parser.parse_args()

    if args.command == "generate":
        for path in generate.write(args.out, args.seed):
            print(f"wrote {path}")
        return

    if args.command == "closeout":
        from wrap import rolling

        cid, created = rolling.add_week(args.date)
        print(f"{'added' if created else 'already there'}: {cid}")
        return

    con = pipeline.run()

    if args.command == "export":
        from wrap import export

        path = export.write(con, pipeline.load_config(), pipeline.ROOT / "web_data" / "wrap.json")
        print(f"wrote {path.relative_to(pipeline.ROOT)}")
        return

    print("\nCampaign summary\n")
    print(con.sql("""
        SELECT campaign_id, advertiser, delivery_pct, dsp_spend_eur, billable_eur,
               lines_to_investigate AS investigate, lines_to_review AS review,
               lines_date_shifted AS date_shift, lines_underdelivered AS under,
               lines_high_ivt AS high_ivt
        FROM campaign_kpis
    """))
    exceptions = con.sql("FROM map_exceptions")
    if exceptions.shape[0]:
        print("IDs missing from the trafficking sheet\n")
        print(exceptions)

    # Imported here so `generate` and the tests of the SQL don't need the
    # PDF libraries.
    from wrap import report

    config = pipeline.load_config()
    out_dir = pipeline.ROOT / config["data"]["output_dir"]
    for path in report.build_all(con, config, out_dir):
        print(f"wrote {path.relative_to(pipeline.ROOT)}")


if __name__ == "__main__":
    main()
