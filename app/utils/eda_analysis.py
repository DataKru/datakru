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
            # PCA
            scaler = StandardScaler()
            scaled_data = scaler.fit_transform(df[numeric_cols].dropna())
            
            results["pca_info"] = {
                "original_dimensions": len(numeric_cols),
                "scaled_data_shape": scaled_data.shape,
                "features_used": list(numeric_cols)
            }
        
        return results
        
    except Exception as e:
        return {"error": f"Error in multivariate analysis: {str(e)}"}

def TimeSeriesAnalysis(df):
    """Simple time series analysis"""
    try:
        results = {}
        
        # Check for date columns
        date_columns = []
        for col in df.columns:
            try:
                pd.to_datetime(df[col], errors='raise')
                date_columns.append(col)
            except:
                pass
        
        if date_columns:
            results["date_columns_found"] = date_columns
            results["time_series_available"] = True
        else:
            results["time_series_available"] = False
            results["message"] = "No date columns found for time series analysis"
        
        return results
        
    except Exception as e:
        return {"error": f"Error in time series analysis: {str(e)}"}

class FitCurvesAnalysis:
    def __init__(self, dataframe):
        self.df = dataframe
        self.plot_data = {}

    def analyze(self, columns=None):
        """Simple fit curves analysis"""
        try:
            if columns is None:
                columns = self.df.select_dtypes(include=[np.number]).columns[:3]  # Limit to 3 columns
            
            results = {}
            for col in columns:
                if col in self.df.columns:
                    col_data = self.df[col].dropna()
                    if len(col_data) > 0:
                        results[col] = {
                            "mean": float(col_data.mean()),
                            "std": float(col_data.std()),
                            "skewness": float(col_data.skew()),
                            "kurtosis": float(col_data.kurtosis())
                        }
            
            return results
            
        except Exception as e:
            return {"error": f"Error in fit curves analysis: {str(e)}"} 