# CS 410 Personalized News Search

This repository contains the PENS preprocessing pipeline and the team handover. The search, ranking, and interface modules are planned in the delivery document.

- [Team handover](docs/HANDOVER.md)
- [Delivery plan](docs/DELIVERY_PLAN.md)
- [PENS setup and output schema](cs410_data/README.md)

For a smoke test with fictional articles and click histories:

```bash
python3 cs410_data/make_fixture.py
python3 cs410_data/prepare_pens.py --data-dir data/fixture \
  --out-dir cs410_data/prepared-smoke --tune-from 2019-07-01 --test-from 2019-07-05
```

The [official PENS page](https://msnews.github.io/pens.html) provides research-use access. After obtaining the files, follow the data setup instructions to reproduce the sample locally.
