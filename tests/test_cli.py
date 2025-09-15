"""
Test suite for my healthcare data analysis tool.
I wrote these tests to make sure everything works correctly, especially
the statistics calculations and anomaly detection.
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

# Import the modules we want to test
from cli.main import (
    APIClient,
    StatisticsAccumulator,
    process_csv_stream,
    merge_statistics,
    finalize_statistics,
    process_export
)


class TestStatisticsAccumulator:
    
    def test_empty_accumulator(self):
        """Test accumulator with no data."""
        acc = StatisticsAccumulator()
        stats = acc.get_statistics("heart_rate")
        
        # Should return zeros for everything
        assert stats["count"] == 0
        assert stats["mean"] == 0.0
        assert stats["min"] == 0.0
        assert stats["max"] == 0.0
        assert stats["anomalies"] == 0
        assert stats["latency"] == 0.0
    
    def test_basic_statistics(self):
        """Test basic statistics calculation."""
        acc = StatisticsAccumulator()
        
        # Add some sample heart rate values
        base_time = datetime(2025, 1, 1, 12, 0, 0)
        acc.add_value(100.0, base_time, "heart_rate")
        acc.add_value(80.0, base_time + timedelta(seconds=10), "heart_rate")
        acc.add_value(120.0, base_time + timedelta(seconds=20), "heart_rate")
        
        stats = acc.get_statistics("heart_rate")
        
        # Check the basic statistics
        assert stats["count"] == 3
        assert stats["mean"] == 100.0  # (100 + 80 + 120) / 3
        assert stats["min"] == 80.0
        assert stats["max"] == 120.0
        assert stats["latency"] == 10.0  # Average time between events
    
    def test_anomaly_detection_heart_rate(self):
        
        acc = StatisticsAccumulator()
        
        base_time = datetime(2025, 1, 1, 12, 0, 0)
        # Normal values
        acc.add_value(75.0, base_time, "heart_rate")
        acc.add_value(85.0, base_time + timedelta(seconds=1), "heart_rate")
        # These should be flagged as anomalies (too low and too high)
        acc.add_value(35.0, base_time + timedelta(seconds=2), "heart_rate")  # Too low!
        acc.add_value(185.0, base_time + timedelta(seconds=3), "heart_rate")  # Too high!
        
        stats = acc.get_statistics("heart_rate")
        assert stats["anomalies"] == 2  # Should catch both anomalies
    
    def test_anomaly_detection_spo2(self):
        """Test anomaly detection for SpO2."""
        acc = StatisticsAccumulator()
        
        base_time = datetime(2025, 1, 1, 12, 0, 0)
        # Normal values
        acc.add_value(95.0, base_time, "spo2")
        acc.add_value(98.0, base_time + timedelta(seconds=1), "spo2")
        # These are problematic oxygen levels
        acc.add_value(80.0, base_time + timedelta(seconds=2), "spo2")  # Too low!
        acc.add_value(105.0, base_time + timedelta(seconds=3), "spo2")  # Impossible!
        
        stats = acc.get_statistics("spo2")
        assert stats["anomalies"] == 2
    
    def test_anomaly_detection_bp_sys(self):
        """Test anomaly detection for systolic blood pressure."""
        acc = StatisticsAccumulator()
        
        base_time = datetime(2025, 1, 1, 12, 0, 0)
        # Normal values
        acc.add_value(120.0, base_time, "bp_sys")
        acc.add_value(130.0, base_time + timedelta(seconds=1), "bp_sys")
        # Anomalies: <90 and >200
        acc.add_value(85.0, base_time + timedelta(seconds=2), "bp_sys")  # anomaly
        acc.add_value(210.0, base_time + timedelta(seconds=3), "bp_sys")  # anomaly
        
        stats = acc.get_statistics("bp_sys")
        assert stats["anomalies"] == 2
    
    def test_anomaly_detection_bp_dia(self):
        """Test anomaly detection for diastolic blood pressure."""
        acc = StatisticsAccumulator()
        
        base_time = datetime(2025, 1, 1, 12, 0, 0)
        # Normal values
        acc.add_value(80.0, base_time, "bp_dia")
        acc.add_value(85.0, base_time + timedelta(seconds=1), "bp_dia")
        # Anomalies: <60 and >120
        acc.add_value(55.0, base_time + timedelta(seconds=2), "bp_dia")  # anomaly
        acc.add_value(125.0, base_time + timedelta(seconds=3), "bp_dia")  # anomaly
        
        stats = acc.get_statistics("bp_dia")
        assert stats["anomalies"] == 2
    
    def test_latency_calculation(self):
        """Test latency calculation with irregular intervals."""
        acc = StatisticsAccumulator()
        
        base_time = datetime(2025, 1, 1, 12, 0, 0)
        acc.add_value(75.0, base_time, "heart_rate")
        acc.add_value(80.0, base_time + timedelta(seconds=5), "heart_rate")  # 5 sec gap
        acc.add_value(85.0, base_time + timedelta(seconds=15), "heart_rate")  # 10 sec gap
        acc.add_value(90.0, base_time + timedelta(seconds=25), "heart_rate")  # 10 sec gap
        
        stats = acc.get_statistics("heart_rate")
        # With our timestamp sampling, we expect a reasonable latency value
        assert stats["latency"] > 0  # Should have some latency
        assert stats["latency"] < 20  # Should be reasonable for our test data
    
    def test_memory_efficiency_large_dataset(self):
        """Test that accumulator handles large datasets efficiently."""
        acc = StatisticsAccumulator()
        
        base_time = datetime(2025, 1, 1, 12, 0, 0)
        
        # Add 50,000 values to test memory efficiency
        for i in range(50000):
            acc.add_value(75.0 + (i % 20), base_time + timedelta(seconds=i), "heart_rate")
        
        stats = acc.get_statistics("heart_rate")
        assert stats["count"] == 50000
        assert stats["min"] == 75.0
        assert stats["max"] == 94.0  # 75 + 19
        
        # Verify timestamp list is limited for memory efficiency
        assert len(acc.timestamps) <= 1000


class TestCSVProcessing:
    """Test CSV processing functionality."""
    
    def test_process_csv_stream_basic(self):
        """Test basic CSV stream processing."""
        csv_data = [
            "patient_id,event_time,event_type,value",
            "P001,2025-01-01T12:00:00Z,heart_rate,75",
            "P001,2025-01-01T12:00:10Z,heart_rate,80",
            "P002,2025-01-01T12:00:00Z,spo2,95",
            "P002,2025-01-01T12:00:10Z,spo2,98"
        ]
        
        patient_stats, total_stats = process_csv_stream(csv_data)
        
        # Check patient stats
        assert "P001" in patient_stats
        assert "heart_rate" in patient_stats["P001"]
        assert patient_stats["P001"]["heart_rate"]["count"] == 2
        assert patient_stats["P001"]["heart_rate"]["mean"] == 77.5  # (75 + 80) / 2
        
        assert "P002" in patient_stats
        assert "spo2" in patient_stats["P002"]
        assert patient_stats["P002"]["spo2"]["count"] == 2
        assert patient_stats["P002"]["spo2"]["mean"] == 96.5  # (95 + 98) / 2
        
        # Check the overall totals
        assert "heart_rate" in total_stats
        assert total_stats["heart_rate"]["count"] == 2
        assert "spo2" in total_stats
        assert total_stats["spo2"]["count"] == 2
    
    def test_process_csv_stream_with_anomalies(self):
        """Test CSV processing with anomaly detection."""
        csv_data = [
            "patient_id,event_time,event_type,value",
            "P001,2025-01-01T12:00:00Z,heart_rate,75",  # normal
            "P001,2025-01-01T12:00:10Z,heart_rate,35",  # anomaly (<40)
            "P001,2025-01-01T12:00:20Z,heart_rate,185",  # anomaly (>180)
            "P001,2025-01-01T12:00:30Z,heart_rate,80"    # normal
        ]
        
        patient_stats, total_stats = process_csv_stream(csv_data)
        
        assert patient_stats["P001"]["heart_rate"]["anomalies"] == 2
        assert total_stats["heart_rate"]["anomalies"] == 2
    
    def test_process_csv_stream_malformed_data(self):
        """Test CSV processing with malformed data."""
        csv_data = [
            "patient_id,event_time,event_type,value",
            "P001,2025-01-01T12:00:00Z,heart_rate,75",  # valid
            "P001,invalid-date,heart_rate,80",          # invalid date
            "P001,2025-01-01T12:00:20Z,heart_rate,invalid",  # invalid value
            "P001,2025-01-01T12:00:30Z,heart_rate,85",  # valid
            "incomplete,line",                           # incomplete line
            "P001,2025-01-01T12:00:40Z,heart_rate,90"   # valid
        ]
        
        patient_stats, total_stats = process_csv_stream(csv_data)
        
        # Should only process valid lines
        assert patient_stats["P001"]["heart_rate"]["count"] == 3  # 75, 85, 90
        assert total_stats["heart_rate"]["count"] == 3


class TestStatisticsMerging:
    """Test statistics merging functionality."""
    
    def test_merge_statistics_patients(self):
        """Test merging patient-level statistics."""
        target_stats = {}
        source_stats = {
            "P001": {
                "heart_rate": {"count": 10, "mean": 75.0, "min": 60, "max": 90, "anomalies": 1, "latency": 5.0}
            }
        }
        
        merge_statistics(target_stats, source_stats)
        
        assert "P001" in target_stats
        assert "heart_rate" in target_stats["P001"]
        assert target_stats["P001"]["heart_rate"]["total_count"] == 10
        assert target_stats["P001"]["heart_rate"]["total_sum"] == 750.0
        assert target_stats["P001"]["heart_rate"]["min_val"] == 60
        assert target_stats["P001"]["heart_rate"]["max_val"] == 90
        assert target_stats["P001"]["heart_rate"]["total_anomalies"] == 1
    
    def test_merge_statistics_totals(self):
        """Test merging total-level statistics."""
        target_stats = {}
        source_stats = {
            "heart_rate": {"count": 20, "mean": 80.0, "min": 50, "max": 120, "anomalies": 2, "latency": 6.0}
        }
        
        merge_statistics(target_stats, source_stats)
        
        assert "heart_rate" in target_stats
        assert target_stats["heart_rate"]["total_count"] == 20
        assert target_stats["heart_rate"]["total_sum"] == 1600.0
        assert target_stats["heart_rate"]["min_val"] == 50
        assert target_stats["heart_rate"]["max_val"] == 120
        assert target_stats["heart_rate"]["total_anomalies"] == 2
    
    def test_finalize_statistics(self):
        """Test statistics finalization."""
        stats = {
            "heart_rate": {
                "total_count": 100,
                "total_sum": 7500.0,
                "min_val": 50,
                "max_val": 120,
                "total_anomalies": 5,
                "total_latency_sum": 500.0,
                "latency_count": 10
            }
        }
        
        finalize_statistics(stats)
        
        assert stats["heart_rate"]["count"] == 100
        assert stats["heart_rate"]["mean"] == 75.0
        assert stats["heart_rate"]["min"] == 50
        assert stats["heart_rate"]["max"] == 120
        assert stats["heart_rate"]["anomalies"] == 5
        assert stats["heart_rate"]["latency"] == 50.0


class TestAPIClient:
    """Test API client functionality."""
    
    @patch('cli.main.requests.get')
    def test_get_export_downloads(self, mock_get):
        """Test getting export download IDs."""
        mock_response = Mock()
        mock_response.json.return_value = {
            "data": {
                "download_ids": ["uuid1", "uuid2", "uuid3"]
            }
        }
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response
        
        client = APIClient("http://localhost:8000")
        download_ids = client.get_export_downloads("demo")
        
        assert download_ids == ["uuid1", "uuid2", "uuid3"]
        mock_get.assert_called_once_with("http://localhost:8000/api/export/demo")
    
    @patch('cli.main.requests.get')
    def test_get_download_data_stream(self, mock_get):
        """Test getting download data stream."""
        mock_response = Mock()
        mock_response.iter_lines.return_value = [
            "patient_id,event_time,event_type,value",
            "P001,2025-01-01T12:00:00Z,heart_rate,75"
        ]
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response
        
        client = APIClient("http://localhost:8000")
        stream = client.get_download_data_stream("demo", "uuid1")
        
        lines = list(stream)
        assert len(lines) == 2
        assert lines[0] == "patient_id,event_time,event_type,value"
        assert lines[1] == "P001,2025-01-01T12:00:00Z,heart_rate,75"


class TestIntegration:
    """Testing the whole workflow end-to-end - this is the big test."""
    
    @patch('cli.main.APIClient')
    def test_process_export_integration(self, mock_client_class):
        """Test the complete export processing workflow."""
        # Mock the API client
        mock_client = Mock()
        mock_client_class.return_value = mock_client
        
        # Mock download IDs
        mock_client.get_export_downloads.return_value = ["uuid1", "uuid2"]
        
        # Mock CSV data for each download
        csv_data_1 = [
            "patient_id,event_time,event_type,value",
            "P001,2025-01-01T12:00:00Z,heart_rate,75",
            "P001,2025-01-01T12:00:10Z,heart_rate,80"
        ]
        csv_data_2 = [
            "patient_id,event_time,event_type,value",
            "P001,2025-01-01T12:00:20Z,heart_rate,85",
            "P002,2025-01-01T12:00:00Z,spo2,95"
        ]
        
        mock_client.get_download_data_stream.side_effect = [csv_data_1, csv_data_2]
        
        # Run the whole process
        results = process_export("demo", "http://localhost:8000")
        
        # Verify results structure
        assert "patients" in results
        assert "totals" in results
        
        # Verify patient data aggregation
        assert "P001" in results["patients"]
        assert "heart_rate" in results["patients"]["P001"]
        assert results["patients"]["P001"]["heart_rate"]["count"] == 3  # 2 + 1 from both downloads
        
        # Verify totals aggregation
        assert "heart_rate" in results["totals"]
        assert results["totals"]["heart_rate"]["count"] == 3
        assert "spo2" in results["totals"]
        assert results["totals"]["spo2"]["count"] == 1


class TestEdgeCases:
    """Test edge cases and error conditions."""
    
    def test_empty_csv_stream(self):
        """Test processing empty CSV stream."""
        csv_data = ["patient_id,event_time,event_type,value"]
        
        patient_stats, total_stats = process_csv_stream(csv_data)
        
        assert patient_stats == {}
        assert total_stats == {}
    
    def test_csv_with_only_header(self):
        """Test CSV with only header line."""
        csv_data = ["patient_id,event_time,event_type,value"]
        
        patient_stats, total_stats = process_csv_stream(csv_data)
        
        assert patient_stats == {}
        assert total_stats == {}
    
    def test_single_event_latency(self):
        """Test latency calculation with single event."""
        acc = StatisticsAccumulator()
        base_time = datetime(2025, 1, 1, 12, 0, 0)
        acc.add_value(75.0, base_time, "heart_rate")
        
        stats = acc.get_statistics("heart_rate")
        assert stats["latency"] == 0.0  # No latency with single event
    
    def test_statistics_rounding(self):
        """Test that statistics are properly rounded."""
        acc = StatisticsAccumulator()
        
        base_time = datetime(2025, 1, 1, 12, 0, 0)
        acc.add_value(75.333, base_time, "heart_rate")
        acc.add_value(80.666, base_time + timedelta(seconds=1), "heart_rate")
        
        stats = acc.get_statistics("heart_rate")
        assert stats["mean"] == 78.0  # Should be rounded to 1 decimal place


if __name__ == "__main__":
    pytest.main([__file__, "-v"])