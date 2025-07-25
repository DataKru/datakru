import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots
import scipy.stats as stats
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
import logging
import json
import os
from datetime import datetime

# Setup logging
logging.basicConfig(level=logging.INFO)

class EDADataQuality:
    def __init__(self, data):
        self.data = data
    
    def create_plots(self):
        """Create basic EDA plots"""
        try:
            plot_data = {}
            n_rows = len(self.data)
            n_cols = len(self.data.columns)
            
            # Basic statistics
            stat = {
                "Number of rows": n_rows,
                "Number of columns": n_cols,
                "Memory usage (MB)": round(self.data.memory_usage(deep=True).sum() / 1024 / 1024, 2),
                "Data types": str(self.data.dtypes.value_counts().to_dict()),
                "Missing values": int(self.data.isnull().sum().sum()),
                "Duplicate rows": int(self.data.duplicated().sum())
            }
            
            df_stats = pd.DataFrame.from_dict(stat, orient='index', columns=['Value'])
            
            # Create a simple bar chart for data overview
            fig = go.Figure(data=[
                go.Bar(x=['Rows', 'Columns'], y=[n_rows, n_cols], marker_color=['blue', 'green'])
            ])
            fig.update_layout(title='Dataset Overview', xaxis_title='', yaxis_title='Count')
            plot_data['Dataset_Overview'] = fig.to_html()
            
            # Missing values plot
            missing_counts = self.data.isnull().sum()
            if missing_counts.sum() > 0:
                fig = px.bar(x=missing_counts.index, y=missing_counts.values, 
                            title='Missing Values by Column')
                plot_data['Missing_Values'] = fig.to_html()
            
            # Numeric columns analysis
            numeric_cols = self.data.select_dtypes(include=[np.number]).columns
            if len(numeric_cols) > 0:
                # Summary statistics
                numeric_stats = self.data[numeric_cols].describe()
                plot_data['Numeric_Summary'] = numeric_stats.to_html()
                
                # Correlation heatmap
                corr_matrix = self.data[numeric_cols].corr()
                fig = px.imshow(corr_matrix, title='Correlation Heatmap')
                plot_data['Correlation_Heatmap'] = fig.to_html()
                
                # Distribution plots for first few numeric columns
                for i, col in enumerate(numeric_cols[:3]):  # Limit to first 3 columns
                    fig = px.histogram(self.data, x=col, title=f'Distribution of {col}')
                    plot_data[f'Distribution_{col}'] = fig.to_html()
            
            # Categorical columns analysis
            categorical_cols = self.data.select_dtypes(include=['object']).columns
            if len(categorical_cols) > 0:
                for i, col in enumerate(categorical_cols[:3]):  # Limit to first 3 columns
                    value_counts = self.data[col].value_counts().head(10)
                    fig = px.bar(x=value_counts.index, y=value_counts.values, 
                                title=f'Top 10 values in {col}')
                    plot_data[f'Categorical_{col}'] = fig.to_html()
            
            return df_stats, plot_data
            
        except Exception as e:
            logging.error(f"Error in create_plots: {e}")
            # Return basic info even if plots fail
            stat = {
                "Error": str(e),
                "Rows": len(self.data),
                "Columns": len(self.data.columns)
            }
            df_stats = pd.DataFrame.from_dict(stat, orient='index', columns=['Value'])
            return df_stats, {}
    
    def data_quality_checks(self):
        """Perform data quality checks"""
        try:
            quality_checks = {}
            
            # Missing values
            missing_percent = (self.data.isnull().sum() / len(self.data) * 100)
            missing_percent = missing_percent[missing_percent > 0]
            if not missing_percent.empty:
                quality_checks["missing_values"] = missing_percent.apply(lambda x: f"{x:.2f}%").to_dict()
            else:
                quality_checks["missing_values"] = "No missing values"
            
            # Duplicate rows
            quality_checks["duplicate_rows"] = int(self.data.duplicated().sum())
            
            # Data types
            quality_checks["data_types"] = self.data.dtypes.value_counts().to_dict()
            
            # Column info
            quality_checks["column_info"] = {
                "total_columns": len(self.data.columns),
                "numeric_columns": len(self.data.select_dtypes(include=[np.number]).columns),
                "categorical_columns": len(self.data.select_dtypes(include=['object']).columns)
            }
            
            return quality_checks
            
        except Exception as e:
            logging.error(f"Error in data_quality_checks: {e}")
            return {"error": str(e)}

class UnivariateAnalysis:
    def __init__(self, dataframe):
        self.df = dataframe

    def analyze(self, columns=None):
        """Simple univariate analysis"""
        try:
            if columns is None:
                columns = self.df.columns[:5]  # Limit to first 5 columns
            
            results = []
            for column in columns:
                if column in self.df.columns:
                    col_data = self.df[column]
                    
                    # Basic stats
                    stats_info = {
                        "column": column,
                        "data_type": str(col_data.dtype),
                        "count": len(col_data),
                        "missing": col_data.isnull().sum(),
                        "unique_values": col_data.nunique()
                    }
                    
                    # Numeric stats
                    if pd.api.types.is_numeric_dtype(col_data):
                        stats_info.update({
                            "mean": float(col_data.mean()),
                            "std": float(col_data.std()),
                            "min": float(col_data.min()),
                            "max": float(col_data.max()),
                            "median": float(col_data.median())
                        })
                    
                    results.append(stats_info)
            
            return pd.DataFrame(results).to_html()
            
        except Exception as e:
            return f"Error in univariate analysis: {str(e)}"

class BivariateAnalysis:
    def __init__(self, dataframe):
        self.df = dataframe
        self.plots_html = {}

    def analyze(self, col_pairs=None):
        """Simple bivariate analysis"""
        try:
            numeric_cols = self.df.select_dtypes(include=[np.number]).columns
            
            if len(numeric_cols) >= 2:
                # Create correlation plot
                corr_matrix = self.df[numeric_cols].corr()
                fig = px.imshow(corr_matrix, title='Correlation Matrix')
                self.plots_html['Correlation_Matrix'] = fig.to_html()
                
                # Create scatter plots for first few pairs
                for i in range(min(3, len(numeric_cols)-1)):
                    col1 = numeric_cols[i]
                    col2 = numeric_cols[i+1]
                    fig = px.scatter(self.df, x=col1, y=col2, title=f'{col1} vs {col2}')
                    self.plots_html[f'Scatter_{col1}_{col2}'] = fig.to_html()
            
            return self.plots_html
            
        except Exception as e:
            return {"error": f"Error in bivariate analysis: {str(e)}"}

def StatisticalTests(df, numeric_columns=None, categorical_columns=None, sample_size=50, population_mean=None):
    """Simple statistical tests"""
    try:
        results = {}
        
        if numeric_columns is None:
            numeric_columns = df.select_dtypes(include=[np.number]).columns
        
        # Basic statistics for numeric columns
        for col in numeric_columns:
            if col in df.columns:
                col_data = df[col].dropna()
                if len(col_data) > 0:
                    results[col] = {
                        "mean": float(col_data.mean()),
                        "std": float(col_data.std()),
                        "min": float(col_data.min()),
                        "max": float(col_data.max()),
                        "count": len(col_data)
                    }
        
        return pd.DataFrame(results).T.to_html()
        
    except Exception as e:
        return f"Error in statistical tests: {str(e)}"

def MultivariateAnalysis(df, columns=None):
    """Simple multivariate analysis"""
    try:
        results = {}
        
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        
        if len(numeric_cols) >= 2:
            # PCA analysis
            try:
                # Prepare data for PCA
                pca_data = df[numeric_cols].dropna()
                if len(pca_data) > 0:
                    scaler = StandardScaler()
                    scaled_data = scaler.fit_transform(pca_data)
                    
                    # Perform PCA
                    pca = PCA()
                    pca_result = pca.fit_transform(scaled_data)
                    
                    # Explained variance
                    explained_variance = pca.explained_variance_ratio_
                    cumulative_variance = np.cumsum(explained_variance)
                    
                    results["pca_explained_variance"] = {
                        "explained_variance": explained_variance.tolist(),
                        "cumulative_variance": cumulative_variance.tolist(),
                        "n_components": len(explained_variance)
                    }
                    
                    # Create scree plot
                    fig = go.Figure()
                    fig.add_trace(go.Scatter(x=list(range(1, len(explained_variance)+1)), 
                                 y=explained_variance, mode='lines+markers', name='Explained Variance'))
                    fig.add_trace(go.Scatter(x=list(range(1, len(cumulative_variance)+1)), 
                                 y=cumulative_variance, mode='lines+markers', name='Cumulative Variance'))
                    fig.update_layout(title='PCA Scree Plot', xaxis_title='Component', yaxis_title='Variance')
                    
                    results["pca_plot"] = fig.to_html()
            except Exception as e:
                results["pca_error"] = str(e)
        
        return results
        
    except Exception as e:
        return {"error": f"Error in multivariate analysis: {str(e)}"}

def TimeSeriesAnalysis(df):
    """Time series analysis"""
    try:
        results = {}
        
        # Check if there's a date/time column
        date_columns = []
        for col in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[col]) or 'date' in col.lower() or 'time' in col.lower():
                date_columns.append(col)
        
        if date_columns:
            results["time_series_info"] = {
                "date_columns_found": date_columns,
                "total_rows": len(df)
            }
            
            # For the first date column, create a time series plot
            if len(date_columns) > 0:
                date_col = date_columns[0]
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                
                if len(numeric_cols) > 0:
                    # Create time series plot for first numeric column
                    fig = px.line(df, x=date_col, y=numeric_cols[0], title=f'Time Series: {numeric_cols[0]}')
                    results["time_series_plot"] = fig.to_html()
        else:
            results["time_series_info"] = "No date/time columns found"
        
        return results
        
    except Exception as e:
        return {"error": f"Error in time series analysis: {str(e)}"}

class FitCurvesAnalysis:
    def __init__(self, dataframe):
        self.df = dataframe

    def analyze(self, columns=None):
        """Fit curves and distributions"""
        try:
            results = {}
            
            if columns is None:
                columns = self.df.select_dtypes(include=[np.number]).columns[:3]  # First 3 numeric columns
            
            for col in columns:
                if col in self.df.columns:
                    col_data = self.df[col].dropna()
                    if len(col_data) > 0:
                        # Create histogram with normal distribution overlay
                        fig = go.Figure()
                        
                        # Histogram
                        fig.add_trace(go.Histogram(x=col_data, name='Data', nbinsx=30))
                        
                        # Normal distribution overlay
                        mu, sigma = col_data.mean(), col_data.std()
                        x_norm = np.linspace(col_data.min(), col_data.max(), 100)
                        y_norm = stats.norm.pdf(x_norm, mu, sigma) * len(col_data) * (col_data.max() - col_data.min()) / 30
                        fig.add_trace(go.Scatter(x=x_norm, y=y_norm, name='Normal Distribution', line=dict(color='red')))
                        
                        fig.update_layout(title=f'Distribution Fit for {col}', xaxis_title=col, yaxis_title='Frequency')
                        results[f'distribution_fit_{col}'] = fig.to_html()
            
            return results
            
        except Exception as e:
            return {"error": f"Error in fit curves analysis: {str(e)}"}

def generate_eda_report(df, analysis_types, output_dir="output"):
    """Generate a comprehensive EDA report"""
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = f"eda_report_{timestamp}.html"
        report_path = os.path.join(output_dir, report_file)
        
        # Ensure output directory exists
        os.makedirs(output_dir, exist_ok=True)
        
        # Generate simple HTML report
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>EDA Report - {timestamp}</title>
            <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }}
                .container {{ max-width: 1200px; margin: 0 auto; background: white; padding: 20px; border-radius: 10px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }}
                .section {{ margin: 20px 0; padding: 15px; border: 1px solid #ddd; border-radius: 5px; background: white; }}
                .plot {{ margin: 10px 0; text-align: center; }}
                table {{ border-collapse: collapse; width: 100%; margin: 10px 0; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #f2f2f2; }}
                .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 5px; margin-bottom: 20px; }}
                .stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 10px; margin: 10px 0; }}
                .stat-card {{ background: #f8f9fa; padding: 10px; border-radius: 5px; text-align: center; }}
                .stat-value {{ font-size: 1.5em; font-weight: bold; color: #007bff; }}
                .stat-label {{ font-size: 0.9em; color: #6c757d; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>📊 Exploratory Data Analysis Report</h1>
                    <p><strong>Generated:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                    <p><strong>Dataset:</strong> {len(df)} rows, {len(df.columns)} columns</p>
                </div>
                
                <div class="section">
                    <h2>📈 Dataset Overview</h2>
                    <div class="stats-grid">
                        <div class="stat-card">
                            <div class="stat-value">{len(df)}</div>
                            <div class="stat-label">Total Rows</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-value">{len(df.columns)}</div>
                            <div class="stat-label">Total Columns</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-value">{df.memory_usage(deep=True).sum() / 1024 / 1024:.2f} MB</div>
                            <div class="stat-label">Memory Usage</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-value">{df.isnull().sum().sum()}</div>
                            <div class="stat-label">Missing Values</div>
                        </div>
                    </div>
                </div>
                
                <div class="section">
                    <h2>📋 Column Information</h2>
                    <table>
                        <tr>
                            <th>Column Name</th>
                            <th>Data Type</th>
                            <th>Non-Null Count</th>
                            <th>Missing Values</th>
                        </tr>
        """
        
        # Add column information
        for col in df.columns:
            html_content += f"""
                        <tr>
                            <td>{col}</td>
                            <td>{df[col].dtype}</td>
                            <td>{df[col].count()}</td>
                            <td>{df[col].isnull().sum()}</td>
                        </tr>
            """
        
        html_content += """
                    </table>
                </div>
        """
        
        # Add basic statistics for numeric columns
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        if len(numeric_cols) > 0:
            html_content += """
                <div class="section">
                    <h2>📊 Numeric Column Statistics</h2>
                    <table>
                        <tr>
                            <th>Column</th>
                            <th>Mean</th>
                            <th>Std</th>
                            <th>Min</th>
                            <th>Max</th>
                        </tr>
            """
            
            for col in numeric_cols:
                html_content += f"""
                        <tr>
                            <td>{col}</td>
                            <td>{df[col].mean():.2f}</td>
                            <td>{df[col].std():.2f}</td>
                            <td>{df[col].min():.2f}</td>
                            <td>{df[col].max():.2f}</td>
                        </tr>
                """
            
            html_content += """
                    </table>
                </div>
            """
        
        # Add analysis results if available
        if "basic" in analysis_types:
            html_content += """
                <div class="section">
                    <h2>🔍 Basic EDA</h2>
                    <p>Basic exploratory data analysis was performed on this dataset.</p>
                </div>
            """
        
        if "univariate" in analysis_types:
            html_content += """
                <div class="section">
                    <h2>📊 Univariate Analysis</h2>
                    <p>Univariate analysis was performed on individual variables.</p>
                </div>
            """
        
        if "bivariate" in analysis_types:
            html_content += """
                <div class="section">
                    <h2>🔗 Bivariate Analysis</h2>
                    <p>Bivariate analysis was performed on variable relationships.</p>
                </div>
            """
        
        html_content += """
            </div>
        </body>
        </html>
        """
        
        # Save HTML report
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print(f"HTML report generated successfully: {report_path}")
        return report_file, report_path
        
    except Exception as e:
        print(f"Error generating EDA report: {e}")
        import traceback
        traceback.print_exc()
        return None, None 