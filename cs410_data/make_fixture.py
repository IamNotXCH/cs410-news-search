"""Create a tiny, fictional PENS-shaped fixture for local smoke tests."""

import argparse
import csv
from pathlib import Path


def write_tsv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(header)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=Path("data/fixture"))
    directory = parser.parse_args().out_dir
    directory.mkdir(parents=True)
    write_tsv(directory / "news.tsv",
              ("News ID", "Headline", "News body", "Category", "Topic"),
              [("N1", "Library opens reading room", "The library added desks.", "local", "library"),
               ("N2", "Park adds bike route", "The new route crosses the park.", "local", "cycling"),
               ("N3", "City funds library books", "The library will get new books.", "local", "library"),
               ("N4", "Market opens downtown", "Local growers sell vegetables.", "food", "market")])
    header = ("UserID", "ClicknewsID", "dwelltime", "exposure_time",
              "pos", "neg", "start", "end", "dwelltime_pos")
    history = ("U1", "N1 N2", "120 10", "6/16/2019 9:00:00 AM#TAB#6/16/2019 9:10:00 AM")
    rows = [(*history, positive, negative, f"{day} 10:00:00 AM",
             f"{day} 10:30:00 AM", dwell)
            for day, positive, negative, dwell in
            (("6/20/2019", "N3", "N4", "55"), ("7/2/2019", "N4", "N3", "30"),
             ("7/8/2019", "N3", "N4", "90"))]
    write_tsv(directory / "train.tsv", header, rows[:2])
    write_tsv(directory / "valid.tsv", header, rows[2:])


if __name__ == "__main__":
    main()
