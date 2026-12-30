# Evaluation

Numbers and graphs for the Results section of the report.

- `garage.messages.json`: all 13 808 messages exported from MongoDB Atlas (`garage.messages`, Export Data -> JSON). Only garage events and gyro readings, no personal data.
- `evaluate.py`: splits the data into test runs, counts lost messages (gaps in `seq`), and computes throughput and relative latency (latency minus the lowest latency of the run, to remove the Pico/laptop clock offset).
- `b_rate.png`, `b_latency.png`, `cdf.png`: the graphs in the report.

Run:
```
pip install matplotlib
python evaluate.py garage.messages.json
```
