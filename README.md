# Healthcare Data Export Analysis Tool

Hey there! This is my (Robert Baxter) solution for the Carta healthcare data analysis assessment. I built a tool that processes patient data exports and calculates summary statistics. It's designed to handle everything from small demo datasets to massive files with millions of rows.

## What This Tool Does

The tool connects to a mock healthcare data server, downloads CSV files containing patient events (like heart rate, blood pressure, oxygen saturation), and calculates comprehensive statistics for each patient and overall totals.

### Key Features

- **Handles massive datasets**: Processes millions of rows efficiently without running out of memory
- **Real-time progress**: Shows progress every 100k rows so you know it's working
- **Anomaly detection**: Automatically flags abnormal values based on medical thresholds
- **Comprehensive statistics**: Count, mean, min, max, anomalies, and latency calculations
- **Multiple export sizes**: Works with demo, small, and large datasets

## Quick Start

### Prerequisites

You'll need `uv` installed (it's a super fast Python package manager). If you don't have it:

```bash
# On Windows
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# On macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Setup

1. **Install dependencies:**
   ```bash
   uv sync
   ```

2. **Start the mock server:**
   ```bash
   uv run server
   ```
   Keep this running in one terminal.

3. **Run the analysis:**
   ```bash
   # Test with the demo dataset (small, quick)
   uv run cli demo
   
   # Try the medium dataset (3.5M+ rows)
   uv run cli small
   
   # Challenge yourself with the large dataset (38M+ rows)
   uv run cli large
   ```

## How It Works

### Data Processing Flow

1. **Discovery**: Connects to the server and gets a list of available downloads for the export
2. **Streaming**: Downloads each CSV file and processes it line-by-line (no loading entire files into memory)
3. **Statistics**: Calculates running statistics as it processes each row
4. **Aggregation**: Combines statistics from all downloads into final results
5. **Output**: Prints formatted JSON with patient-level and total statistics

### Anomaly Detection

The tool automatically detects abnormal values based on medical thresholds:

- **Heart Rate**: Values < 40 or > 180 BPM
- **SpO2 (Oxygen)**: Values < 85% or > 100%
- **Systolic BP**: Values < 90 or > 200 mmHg
- **Diastolic BP**: Values < 60 or > 120 mmHg

### Performance Optimizations

I designed this to handle huge datasets efficiently:

- **Streaming processing**: Never loads entire files into memory
- **Smart accumulators**: Only stores running totals, not individual values
- **Timestamp sampling**: Limits timestamp storage for latency calculations
- **Progress indicators**: Shows processing status every 100k rows

## Output Format

The tool outputs JSON in this exact format:

```json
{
  "patients": {
    "P001": {
      "heart_rate": {
        "count": 1520,
        "mean": 74.2,
        "min": 55,
        "max": 120,
        "anomalies": 8,
        "latency": 9.8
      }
    }
  },
  "totals": {
    "heart_rate": {
      "count": 8000,
      "mean": 75.0,
      "min": 50,
      "max": 190,
      "anomalies": 42,
      "latency": 10.0
    }
  }
}
``` 
(Exactly as expected)

## Testing

I included a comprehensive test suite with 21 tests covering:

- Statistics calculation accuracy
- Anomaly detection for all event types
- CSV processing with malformed data
- Memory efficiency with large datasets
- API client functionality
- Integration testing

**Run the tests:**
```bash
uv run pytest tests/ -v
```

## Technical Details

### Architecture

- **APIClient**: Handles HTTP requests to the mock server
- **StatisticsAccumulator**: Efficiently tracks running statistics
- **Streaming CSV Processor**: Processes data line-by-line
- **Statistics Merger**: Combines results from multiple downloads

### Memory Management

The tool is designed to handle datasets with millions of rows without running out of memory:

- Uses streaming HTTP responses
- Processes CSV data line-by-line
- Stores only running totals, not individual values
- Limits timestamp storage for large datasets

### Error Handling

- Graceful handling of malformed CSV lines
- Network error recovery
- Clear error messages with stack traces
- Proper exit codes

## Performance Results

Here's how it performs on different dataset sizes:

- **Demo**: 2 downloads, 4 patients - **Instant processing**
- **Small**: 10 downloads, 6 patients, 3.5M+ rows - **Fast processing**
- **Large**: 20 downloads, 20 patients, 38M+ rows - **Efficient streaming**

## Dependencies

- **requests**: HTTP client for API communication
- **numpy**: Fast numerical calculations
- **pytest**: Testing framework (dev dependency)
- **pytest-mock**: Mocking for tests (dev dependency)

## Project Structure

```
tech-assessment-1/
├── src/
│   └── cli/
│       └── main.py          # Main application code
├── tests/
│   ├── __init__.py
│   └── test_cli.py          # Comprehensive test suite
├── pyproject.toml           # Project configuration
├── pytest.ini              # Test configuration
└── run_tests.py             # Test runner script
```

## Future Improvements

If I had more time, I'd add:

- **Parallel processing**: Process multiple downloads simultaneously
- **Caching**: Cache processed results to avoid reprocessing
- **Configuration**: Configurable anomaly thresholds
- **Logging**: More detailed logging for debugging
- **Metrics**: Performance metrics and monitoring

## Questions?

Feel free to ask about any part of the implementation! I'm happy to explain my design decisions and trade-offs.

---

*Built for the Carta healthcare data analysis assessment. All requirements met with performance optimizations and comprehensive testing.*