#!/usr/bin/env python3
"""
Test script for EDA functionality
"""

import pandas as pd
import numpy as np
import os

def create_test_data():
    """Create test data for EDA"""
    # Create a sample dataset
    np.random.seed(42)
    n_samples = 1000
    
    data = {
        'age': np.random.normal(35, 10, n_samples),
        'income': np.random.normal(50000, 15000, n_samples),
        'education': np.random.choice(['High School', 'Bachelor', 'Master', 'PhD'], n_samples),
        'city': np.random.choice(['New York', 'Los Angeles', 'Chicago', 'Houston', 'Phoenix'], n_samples),
        'satisfaction': np.random.choice([1, 2, 3, 4, 5], n_samples),
        'date': pd.date_range('2023-01-01', periods=n_samples, freq='D'),
        'score': np.random.uniform(0, 100, n_samples)
    }
    
    df = pd.DataFrame(data)
    
    # Add some missing values
    df.loc[np.random.choice(df.index, 50), 'income'] = np.nan
    df.loc[np.random.choice(df.index, 30), 'education'] = np.nan
    
    # Save to CSV
    test_file = 'uploads/test_data.csv'
    os.makedirs('uploads', exist_ok=True)
    df.to_csv(test_file, index=False)
    
    print(f"Test data created: {test_file}")
    print(f"Shape: {df.shape}")
    print(f"Columns: {list(df.columns)}")
    
    return test_file

def test_eda_imports():
    """Test if EDA modules can be imported"""
    try:
        from app.utils.eda_analysis import (
            EDADataQuality, 
            UnivariateAnalysis, 
            BivariateAnalysis, 
            FitCurvesAnalysis,
            StatisticalTests,
            MultivariateAnalysis,
            TimeSeriesAnalysis
        )
        print("✅ All EDA modules imported successfully")
        return True
    except Exception as e:
        print(f"❌ Error importing EDA modules: {e}")
        return False

def test_eda_analysis():
    """Test EDA analysis on sample data"""
    try:
        from app.utils.eda_analysis import EDADataQuality, UnivariateAnalysis
        
        # Create test data
        test_file = create_test_data()
        
        # Load data
        df = pd.read_csv(test_file)
        
        # Test basic EDA
        eda_analyzer = EDADataQuality(df)
        df_stats, plot_data = eda_analyzer.create_plots()
        quality_checks = eda_analyzer.data_quality_checks()
        
        print("✅ Basic EDA analysis completed")
        print(f"Statistics shape: {df_stats.shape}")
        print(f"Number of plots: {len(plot_data)}")
        print(f"Quality checks: {len(quality_checks)}")
        
        # Test univariate analysis
        univariate_analyzer = UnivariateAnalysis(df)
        univariate_results = univariate_analyzer.analyze()
        
        print("✅ Univariate analysis completed")
        print(f"Results length: {len(univariate_results)}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error in EDA analysis: {e}")
        return False

if __name__ == "__main__":
    print("Testing EDA functionality...")
    
    # Test imports
    if not test_eda_imports():
        exit(1)
    
    # Test analysis
    if not test_eda_analysis():
        exit(1)
    
    print("✅ All EDA tests passed!") 