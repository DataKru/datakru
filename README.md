# Data Engineering Application

A modern data engineering platform with a beautiful UI for data ingestion, quality checks, and automated EDA.

## Features

### Current Features
- **Data Ingestion**: Import data from multiple sources
  - File Upload (CSV, Excel, Parquet, JSON)
  - API Connection
  - SQL Database Connection (PostgreSQL, MySQL, SQL Server)
- **Auto EDA**: Automated Exploratory Data Analysis
  - Comprehensive profiling reports
  - Data quality metrics
  - Statistical insights
- **Data Quality Checks**:
  - Missing value analysis
  - Duplicate detection
  - Data type validation
- **Data Visualization**:
  - Interactive charts (histograms, scatter plots, bar charts, etc.)
  - Customizable visualization options

### Coming Soon
- Data Transformation Pipeline
- Data Validation Rules
- Scheduling and Monitoring
- Data Lineage Tracking

## Tech Stack
- **Backend**: FastAPI
- **Frontend**: HTML, JavaScript, TailwindCSS
- **Data Processing**: Pandas, NumPy
- **Visualization**: Plotly
- **EDA**: ydata-profiling (formerly pandas-profiling)

## Setup and Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd dataengineeringapp
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Run the application:
```bash
python main.py
```

5. Access the application at http://localhost:8000

## Project Structure
```
dataengineeringapp/
├── app/                    # FastAPI application
│   ├── main.py            # Main application entry point
│   ├── routers/           # API route handlers
│   │   ├── ingestion.py   # Data ingestion endpoints
│   │   └── eda.py         # EDA and visualization endpoints
│   ├── models/            # Pydantic models
│   │   └── ingestion_models.py
│   ├── services/          # Business logic
│   └── utils/             # Utility functions
│       └── db_utils.py    # Database utilities
├── static/                # Static files
│   └── reports/           # Generated reports
├── templates/             # HTML templates
│   └── index.html         # Main UI template
├── uploads/               # Uploaded files storage
├── main.py                # Application entry point
└── requirements.txt       # Project dependencies
```

## Usage

1. **Data Ingestion**:
   - Upload a file (CSV, Excel, Parquet, JSON)
   - Connect to an API endpoint
   - Connect to a SQL database

2. **Data Quality Checks**:
   - View missing value statistics
   - Check for duplicates
   - Analyze column data types

3. **Automated EDA**:
   - Generate comprehensive profiling reports
   - Visualize data distributions
   - Explore correlations and relationships

4. **Data Visualization**:
   - Create various chart types
   - Customize visualizations
   - Export and share insights
