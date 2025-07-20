# Exploratory Data Analysis (EDA) Module

## Overview

The EDA module provides comprehensive exploratory data analysis capabilities for the DataKru platform. It includes multiple analysis types that can be run individually or as part of an automated analysis.

## Features

### Analysis Types

1. **Basic EDA**
   - Data completeness statistics
   - Missing values analysis
   - Data quality checks
   - Length distribution analysis
   - Orphan and newborn value detection

2. **Univariate Analysis**
   - Quantile tables for numeric variables
   - Frequency tables for categorical variables
   - Bar charts for categorical data
   - Cumulative distribution functions
   - Histograms with KDE plots

3. **Bivariate Analysis**
   - Cross-tabulation for categorical variables
   - 2D histograms for numeric variables
   - Correlation analysis
   - Scatter plots

4. **Multivariate Analysis**
   - Principal Component Analysis (PCA)
   - Variable distribution plots
   - 3D scatter plots
   - Parallel coordinates plots

5. **Statistical Tests**
   - Shapiro-Wilk test for normality
   - Pairwise t-tests
   - Kolmogorov-Smirnov tests
   - Chi-square tests for independence
   - One-way ANOVA

6. **Fit Curves & Distributions**
   - KDE plots
   - Q-Q plots for normality testing
   - Polynomial curve fitting
   - Isotonic regression
   - Kolmogorov-Smirnov goodness of fit tests

7. **Time Series Analysis**
   - Augmented Dickey-Fuller (ADF) test
   - KPSS test for stationarity
   - Zivot-Andrews test for structural breaks
   - Mann-Kendall trend test
   - Auto-correlation and partial auto-correlation functions
   - Time series plots with structural breaks

## API Endpoints

### Run EDA Analysis
```http
POST /api/eda/run-eda
```

**Parameters:**
- `file_path`: Path to the data file
- `analysis_types`: List of analysis types to run
- `target_column`: Optional target column for specific analyses

**Example:**
```json
{
    "file_path": "uploads/data.csv",
    "analysis_types": ["univariate", "bivariate", "multivariate"],
    "target_column": "target"
}
```

### Run Auto EDA
```http
POST /api/eda/run-auto-eda
```

**Parameters:**
- `file_path`: Path to the data file
- `target_column`: Optional target column

### Upload and Analyze
```http
POST /api/eda/upload-and-analyze
```

**Parameters:**
- `file`: Uploaded file
- `analysis_types`: List of analysis types
- `target_column`: Optional target column

### Get EDA Configuration
```http
GET /api/eda/get-eda-config
```

## Web Interface

Access the EDA interface at: `/tools/eda`

### Features:
- File selection from uploaded files
- Data preview (first 5 rows)
- Column selection for target variables
- Analysis type selection
- Upload and analyze functionality
- Results display with accordion interface

## Dependencies

The EDA module requires the following additional dependencies:

```txt
scipy>=1.10.0
statsmodels>=0.14.0
openpyxl>=3.1.0
dask[complete]>=2023.0.0
dataprep>=0.4.5
seaborn>=0.12.0
matplotlib>=3.7.0
azure-storage-blob>=12.17.0
```

## File Support

The EDA module supports the following file formats:
- CSV files
- Excel files (.xlsx, .xls)
- JSON files
- Parquet files

## Usage Examples

### Python API Usage

```python
from app.utils.eda_analysis import EDADataQuality, UnivariateAnalysis

# Load data
df = pd.read_csv('data.csv')

# Basic EDA
eda_analyzer = EDADataQuality(df)
df_stats, plot_data = eda_analyzer.create_plots()
quality_checks = eda_analyzer.data_quality_checks()

# Univariate analysis
univariate_analyzer = UnivariateAnalysis(df)
univariate_results = univariate_analyzer.analyze()

# Bivariate analysis
bivariate_analyzer = BivariateAnalysis(df)
bivariate_analyzer.analyze()
bivariate_plots = bivariate_analyzer.plots_html
```

### Web Interface Usage

1. Navigate to `/tools/eda`
2. Select a file from the dropdown or upload a new file
3. Choose analysis types to run
4. Optionally select a target column
5. Click "Run EDA Analysis" or "Run Auto EDA"
6. View results in the accordion interface

## Testing

Run the test script to verify EDA functionality:

```bash
cd dataengineeringapp
python test_eda.py
```

## Architecture

### Core Classes

- **EDADataQuality**: Basic EDA functionality, quality checks, statistics
- **UnivariateAnalysis**: Single variable analysis
- **BivariateAnalysis**: Two variable analysis
- **FitCurvesAnalysis**: Curve fitting and distribution analysis
- **StatisticalTests**: Various statistical tests
- **MultivariateAnalysis**: PCA and multivariate techniques
- **TimeSeriesAnalysis**: Time series specific analysis

### Router Structure

- **eda.py**: FastAPI router with EDA endpoints
- **web_pages.py**: Web interface routes
- **ingestion.py**: File handling and preview endpoints

## Error Handling

The EDA module includes comprehensive error handling:
- File format validation
- Missing data handling
- Graceful degradation when analysis fails
- Detailed error messages for debugging

## Performance Considerations

- Large datasets are processed in chunks
- Memory-efficient operations for big data
- Caching of intermediate results
- Background processing for long-running analyses

## Future Enhancements

- Interactive visualizations with Plotly
- Export capabilities for reports
- Custom analysis workflows
- Integration with data quality tools
- Real-time streaming analysis 