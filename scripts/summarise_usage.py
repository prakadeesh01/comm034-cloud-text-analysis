"""Daily usage totals behind the A7 cost discussion, from the files fetch_usage.sh writes."""
import collections
import json
import sys
from pathlib import Path

CLASS_A = {"WriteObject", "ComposeObject", "ListObjects", "SetIamPolicy"}


def load(path):
    """Read one Cloud Monitoring export.

    Args:
        path: JSON file written by fetch_usage.sh.

    Returns:
        List of time series, empty when the metric had no data.
    """
    return json.loads(Path(path).read_text(encoding="utf-8")).get("timeSeries", [])


def point_value(point):
    """Return a point's number, whichever value type it carries."""
    value = point["value"]
    return float(value["doubleValue"]) if "doubleValue" in value else int(value["int64Value"])


def totals(series, label):
    """Sum hourly points per day and label.

    Args:
        series: Time series from load().
        label: Function returning the grouping label for a series.

    Returns:
        Counter keyed by (day, label).
    """
    out = collections.Counter()
    for s in series:
        for p in s["points"]:
            out[(p["interval"]["startTime"][:10], label(s))] += point_value(p)
    return out


def service(s):
    """Cloud Run service name of a series."""
    return s["resource"]["labels"]["service_name"]


def everything(s):
    """Single label, so every series is summed together."""
    return "all"


def main(folder="usage"):
    """Print daily requests and billable seconds per Cloud Run service, then Firestore and Storage totals.

    Args:
        folder: Folder holding the JSON files from fetch_usage.sh.
    """
    d = Path(folder)
    requests = totals(load(d / "run_request_count.json"), service)
    seconds = totals(load(d / "run_billable_instance_time.json"), service)
    print("day,service,requests,billable_seconds")
    for day, name in sorted(set(requests) | set(seconds)):
        print(f"{day},{name},{requests[(day, name)]},{seconds[(day, name)]:.1f}")
    for name in sorted({n for _, n in seconds}):
        print(f"total,{name},{sum(v for (_, n), v in requests.items() if n == name)},"
              f"{sum(v for (_, n), v in seconds.items() if n == name):.1f}")
    reads = sum(totals(load(d / "firestore_read_count.json"), everything).values())
    writes = sum(totals(load(d / "firestore_write_count.json"), everything).values())
    print(f"\nFirestore document reads {reads}, writes {writes}")
    class_a = collections.Counter()
    for s in load(d / "storage_request_count.json"):
        if s["metric"]["labels"]["method"] in CLASS_A:
            class_a[s["resource"]["labels"]["bucket_name"]] += sum(point_value(p) for p in s["points"])
    print(f"\nCloud Storage Class A operations: {sum(class_a.values())}")
    for bucket, n in class_a.most_common():
        print(f"  {bucket}: {n}")


if __name__ == "__main__":
    main(*sys.argv[1:])
