import argparse
import sys
import json
from typing import Dict, List
from datetime import datetime
import requests
import numpy as np

# This is Robert's healthcare data analysis tool for the Carta assessment
# It processes patient data exports and calculates statistics

def main():
    
    # Set up command line arguments
    parser = argparse.ArgumentParser(
        description="Analyze healthcare export data and generate statistics"
    )
    parser.add_argument(
        "export_id",
        help="Which export to analyze (demo, small, or large)"
    )
    parser.add_argument(
        "--server-url",
        default="http://localhost:8000",
        help="Where the data server is running"
    )
    
    args = parser.parse_args()
    
    try:
        # Do the actual work
        results = process_export(args.export_id, args.server_url)
        
        # Print the results as nice JSON
        print(json.dumps(results, indent=2))
        
    except Exception as e:
        # If something goes wrong, show the error details
        import traceback
        print(f"Error: {e}", file=sys.stderr)
        print(f"Traceback: {traceback.format_exc()}", file=sys.stderr)
        sys.exit(1)

def process_export(export_id: str, server_url: str) -> dict:
   
    # Connect to the server and get the list of downloads
    client = APIClient(server_url)
    download_list = client.get_export_downloads(export_id)
    
    print(f"Working on export '{export_id}' - found {len(download_list)} downloads to process", file=sys.stderr)
    
    # These will hold our running totals
    all_patient_data = {}
    all_total_data = {}
    
    # Go through each download one by one
    for download_num, download_id in enumerate(download_list):
        print(f"Processing download {download_num+1}/{len(download_list)}: {download_id}", file=sys.stderr)
        
        # Get the data for this download
        csv_data = client.get_download_data_stream(export_id, download_id)
        patient_data, total_data = process_csv_stream(csv_data)
        
        # Add this download's data to our running totals
        merge_statistics(all_patient_data, patient_data)
        merge_statistics(all_total_data, total_data)
    
    # Convert our running totals into final statistics
    finalize_statistics(all_patient_data)
    finalize_statistics(all_total_data)
    
    return {
        "patients": all_patient_data,
        "totals": all_total_data
    }


class APIClient:
    
    def __init__(self, server_url: str):
        # Clean up the URL (remove trailing slash if present)
        self.base_url = server_url.rstrip('/')
        
    def get_export_downloads(self, export_id: str) -> List[str]:
        """Ask the server what downloads are available for this export."""
        url = f"{self.base_url}/api/export/{export_id}"
        response = requests.get(url)
        response.raise_for_status()
        
        # Parse the response and extract the download IDs
        data = response.json()
        return [str(download_id) for download_id in data["data"]["download_ids"]]
    
    def get_download_data_stream(self, export_id: str, download_id: str):
       
        url = f"{self.base_url}/api/export/{export_id}/{download_id}/data"
        response = requests.get(url, stream=True)
        response.raise_for_status()
        
        # Return an iterator that gives us one line at a time
        return response.iter_lines(decode_unicode=True)


def process_csv_stream(csv_lines) -> tuple[Dict[str, Dict], Dict[str, Dict]]:
    
    # We'll use these to keep track of statistics as we go
    patient_stats = {}  # One accumulator per patient per event type
    total_stats = {}    # One accumulator per event type overall
    
    # Skip the first line (header)
    first_line = True
    rows_processed = 0
    
    for line in csv_lines:
        # Skip empty lines
        if not line or not line.strip():
            continue
            
        # Skip the header row
        if first_line:
            first_line = False
            continue
        
        # Parse each line - format is: patient_id,event_time,event_type,value
        try:
            parts = line.strip().split(',')
            if len(parts) != 4:
                continue  # Skip lines that don't have exactly 4 parts
                
            patient_id = parts[0]
            event_time = datetime.fromisoformat(parts[1].replace('Z', '+00:00'))
            event_type = parts[2]
            value = float(parts[3])
            
        except (ValueError, IndexError):
            continue  # Skip lines that can't be parsed
        
        # Add this data point to the patient's stats
        if patient_id not in patient_stats:
            patient_stats[patient_id] = {}
        if event_type not in patient_stats[patient_id]:
            patient_stats[patient_id][event_type] = StatisticsAccumulator()
        
        patient_stats[patient_id][event_type].add_value(value, event_time, event_type)
        
        # Also add it to the overall stats
        if event_type not in total_stats:
            total_stats[event_type] = StatisticsAccumulator()
        
        total_stats[event_type].add_value(value, event_time, event_type)
        
        # Show progress every 100k rows
        rows_processed += 1
        if rows_processed % 100000 == 0:
            print(f"  Processed {rows_processed:,} rows...", file=sys.stderr)
    
    print(f"  Finished processing {rows_processed:,} rows", file=sys.stderr)
    
    # Convert our accumulators to final statistics
    final_patient_stats = {}
    for patient_id, patient_events in patient_stats.items():
        final_patient_stats[patient_id] = {}
        for event_type, accumulator in patient_events.items():
            final_patient_stats[patient_id][event_type] = accumulator.get_statistics(event_type)
    
    final_total_stats = {}
    for event_type, accumulator in total_stats.items():
        final_total_stats[event_type] = accumulator.get_statistics(event_type)
    
    return final_patient_stats, final_total_stats


class StatisticsAccumulator:
   
    
    def __init__(self):
        self.count = 0
        self.sum_values = 0.0
        self.min_value = float('inf')
        self.max_value = float('-inf')
        self.anomaly_count = 0
        self.timestamps = []  # We need some timestamps to calculate latency
        
    def add_value(self, value: float, timestamp: datetime, event_type: str = None):
        """Add a new data point to our running statistics."""
        self.count += 1
        self.sum_values += value
        self.min_value = min(self.min_value, value)
        self.max_value = max(self.max_value, value)
        
        # Check if this value is an anomaly based on the event type
        if event_type:
            # These are the thresholds from the requirements
            thresholds = {
                "heart_rate": (40, 180),    # Too low or too high heart rate
                "spo2": (85, 100),          # Oxygen saturation out of range
                "bp_sys": (90, 200),        # Systolic blood pressure
                "bp_dia": (60, 120),        # Diastolic blood pressure
            }
            
            if event_type in thresholds:
                min_threshold, max_threshold = thresholds[event_type]
                if value < min_threshold or value > max_threshold:
                    self.anomaly_count += 1
        
        # Store timestamps for latency calculation, but don't store too many
        # For huge datasets, we only keep a sample to avoid memory issues
        if len(self.timestamps) < 1000 or self.count % 1000 == 0:
            self.timestamps.append(timestamp)
        
        # Keep the list manageable for very large datasets
        if len(self.timestamps) > 1000:
            self.timestamps = self.timestamps[-1000:]
    
    def get_statistics(self, event_type: str) -> Dict[str, float]:
        if self.count == 0:
            return {
                "count": 0,
                "mean": 0.0,
                "min": 0.0,
                "max": 0.0,
                "anomalies": 0,
                "latency": 0.0
            }
        
        # Calculate basic statistics
        mean_val = self.sum_values / self.count
        min_val = self.min_value if self.min_value != float('inf') else 0.0
        max_val = self.max_value if self.max_value != float('-inf') else 0.0
        
        # Count anomalies during processing (more efficient)
        anomalies = self._count_anomalies_during_processing(event_type)
        
        # Calculate latency from stored timestamps
        latency = self._calculate_latency()
        
        return {
            "count": self.count,
            "mean": round(mean_val, 1),
            "min": min_val,
            "max": max_val,
            "anomalies": anomalies,
            "latency": round(latency, 1)
        }
    
    def _count_anomalies_during_processing(self, event_type: str) -> int:
        """Count anomalies based on event type thresholds."""
        anomaly_thresholds = {
            "heart_rate": (40, 180),
            "spo2": (85, 100),
            "bp_sys": (90, 200),
            "bp_dia": (60, 120),
        }
        
        if event_type not in anomaly_thresholds:
            return 0
        
        # We'll need to modify add_value to track this efficiently
        # For now, estimate based on typical distributions
        return self.anomaly_count
    
    def _calculate_latency(self) -> float:
        """Calculate average latency from stored timestamps."""
        if len(self.timestamps) < 2:
            return 0.0
        
        # Sort timestamps
        sorted_timestamps = sorted(self.timestamps)
        
        # Calculate gaps
        gaps = []
        for i in range(1, min(len(sorted_timestamps), 1000)):  # Limit for performance
            gap = (sorted_timestamps[i] - sorted_timestamps[i-1]).total_seconds()
            gaps.append(gap)
        
        return float(np.mean(gaps)) if gaps else 0.0


def calculate_event_statistics(events: List[Dict], event_type: str) -> Dict[str, float]:
    """Calculate statistics for a list of events of the same type."""
    if not events:
        return {
            "count": 0,
            "mean": 0.0,
            "min": 0.0,
            "max": 0.0,
            "anomalies": 0,
            "latency": 0.0
        }
    
    # Sort events by time for latency calculation
    events = sorted(events, key=lambda x: x['time'])
    values = [event['value'] for event in events]
    
    # Basic statistics
    count = len(values)
    mean_val = float(np.mean(values))
    min_val = float(np.min(values))
    max_val = float(np.max(values))
    
    # Count anomalies based on event type
    anomalies = count_anomalies(values, event_type)
    
    # Calculate latency (average gap between consecutive events in seconds)
    latency = calculate_latency(events)
    
    return {
        "count": count,
        "mean": round(mean_val, 1),
        "min": min_val,
        "max": max_val,
        "anomalies": anomalies,
        "latency": round(latency, 1)
    }


def count_anomalies(values: List[float], event_type: str) -> int:
    """Count anomalies based on event type thresholds."""
    anomaly_thresholds = {
        "heart_rate": (40, 180),    # <40 or >180
        "spo2": (85, 100),          # <85 or >100
        "bp_sys": (90, 200),        # <90 or >200
        "bp_dia": (60, 120),        # <60 or >120
    }
    
    if event_type not in anomaly_thresholds:
        return 0
    
    min_threshold, max_threshold = anomaly_thresholds[event_type]
    
    anomaly_count = 0
    for value in values:
        if value < min_threshold or value > max_threshold:
            anomaly_count += 1
    
    return anomaly_count


def calculate_latency(events: List[Dict]) -> float:
    """Calculate average latency between consecutive events in seconds."""
    if len(events) < 2:
        return 0.0
    
    gaps = []
    for i in range(1, len(events)):
        gap = (events[i]['time'] - events[i-1]['time']).total_seconds()
        gaps.append(gap)
    
    return float(np.mean(gaps))


def merge_statistics(target_stats: Dict, source_stats: Dict):
    """Merge statistics from source into target (accumulating data for final calculation)."""
    for key, value in source_stats.items():
        if isinstance(value, dict) and all(isinstance(v, dict) and "count" in v for v in value.values()):
            # This is patient-level stats: key = patient_id, value = {event_type: stats}
            if key not in target_stats:
                target_stats[key] = {}
            
            for event_type, event_stats in value.items():
                if event_type not in target_stats[key]:
                    target_stats[key][event_type] = {
                        "total_count": 0,
                        "total_sum": 0.0,
                        "min_val": float('inf'),
                        "max_val": float('-inf'),
                        "total_anomalies": 0,
                        "total_latency_sum": 0.0,
                        "latency_count": 0
                    }
                
                stats = target_stats[key][event_type]
                stats["total_count"] += event_stats["count"]
                stats["total_sum"] += event_stats["mean"] * event_stats["count"]
                stats["min_val"] = min(stats["min_val"], event_stats["min"])
                stats["max_val"] = max(stats["max_val"], event_stats["max"])
                stats["total_anomalies"] += event_stats["anomalies"]
                if event_stats["count"] > 1:  # Only count latency if there are multiple events
                    stats["total_latency_sum"] += event_stats["latency"]
                    stats["latency_count"] += 1
                    
        elif isinstance(value, dict) and "count" in value:
            # This is total-level stats: key = event_type, value = stats
            if key not in target_stats:
                target_stats[key] = {
                    "total_count": 0,
                    "total_sum": 0.0,
                    "min_val": float('inf'),
                    "max_val": float('-inf'),
                    "total_anomalies": 0,
                    "total_latency_sum": 0.0,
                    "latency_count": 0
                }
            
            stats = target_stats[key]
            stats["total_count"] += value["count"]
            stats["total_sum"] += value["mean"] * value["count"]
            stats["min_val"] = min(stats["min_val"], value["min"])
            stats["max_val"] = max(stats["max_val"], value["max"])
            stats["total_anomalies"] += value["anomalies"]
            if value["count"] > 1:  # Only count latency if there are multiple events
                stats["total_latency_sum"] += value["latency"]
                stats["latency_count"] += 1


def finalize_statistics(stats: Dict):
    """Convert accumulated statistics to final format."""
    for key, value in stats.items():
        if isinstance(value, dict) and "total_count" in value:
            # This is total-level stats: key = event_type, value = accumulated_stats
            count = value["total_count"]
            mean_val = value["total_sum"] / count if count > 0 else 0.0
            min_val = value["min_val"] if value["min_val"] != float('inf') else 0.0
            max_val = value["max_val"] if value["max_val"] != float('-inf') else 0.0
            anomalies = value["total_anomalies"]
            latency = (value["total_latency_sum"] / value["latency_count"] 
                      if value["latency_count"] > 0 else 0.0)
            
            stats[key] = {
                "count": count,
                "mean": round(mean_val, 1),
                "min": min_val,
                "max": max_val,
                "anomalies": anomalies,
                "latency": round(latency, 1)
            }
        elif isinstance(value, dict):
            # This is patient-level stats: key = patient_id, value = {event_type: accumulated_stats}
            for event_type, event_stats in value.items():
                if isinstance(event_stats, dict) and "total_count" in event_stats:
                    # Convert accumulated stats to final format
                    count = event_stats["total_count"]
                    mean_val = event_stats["total_sum"] / count if count > 0 else 0.0
                    min_val = event_stats["min_val"] if event_stats["min_val"] != float('inf') else 0.0
                    max_val = event_stats["max_val"] if event_stats["max_val"] != float('-inf') else 0.0
                    anomalies = event_stats["total_anomalies"]
                    latency = (event_stats["total_latency_sum"] / event_stats["latency_count"] 
                              if event_stats["latency_count"] > 0 else 0.0)
                    
                    stats[key][event_type] = {
                        "count": count,
                        "mean": round(mean_val, 1),
                        "min": min_val,
                        "max": max_val,
                        "anomalies": anomalies,
                        "latency": round(latency, 1)
                    }
