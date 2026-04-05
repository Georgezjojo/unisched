#!/usr/bin/env python3
"""
Data Preprocessing for University Timetable AI Training
Preprocesses historical timetable data for machine learning models
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
import pickle
import os
from typing import Dict, List, Tuple, Any, Optional
import warnings
warnings.filterwarnings('ignore')

class TimetableDataPreprocessor:
    """Preprocesses timetable data for AI model training"""
    
    def __init__(self, data_path: Optional[str] = None):
        """
        Initialize the preprocessor
        
        Args:
            data_path: Path to raw data CSV file
        """
        self.data_path = data_path
        self.data: Optional[pd.DataFrame] = None
        self.processed_data: Optional[pd.DataFrame] = None
        self.encoders: Dict[str, Any] = {}
        self.normalization_params: Dict[str, Any] = {}
        self.feature_columns: List[str] = []
        self.label_columns: List[str] = []
        
    def load_data(self, data_path: Optional[str] = None) -> pd.DataFrame:
        """
        Load raw timetable data from CSV or database
        
        Args:
            data_path: Path to data file (optional)
            
        Returns:
            DataFrame with raw data
        """
        if data_path:
            self.data_path = data_path
            
        if not self.data_path:
            raise ValueError("No data path provided")
            
        print(f"Loading data from {self.data_path}")
        
        # Load data (simulating from CSV, in production would be from database)
        if self.data_path.endswith('.csv'):
            self.data = pd.read_csv(self.data_path)
        elif self.data_path.endswith('.json'):
            with open(self.data_path, 'r') as f:
                self.data = pd.DataFrame(json.load(f))
        else:
            # Simulate data loading for demonstration
            self.data = self._generate_sample_data()
            
        print(f"Loaded {len(self.data)} records")
        return self.data
    
    def _generate_sample_data(self) -> pd.DataFrame:
        """Generate sample timetable data for testing"""
        print("Generating sample data...")
        
        # Sample data structure
        data = {
            'unit_id': np.arange(1, 101),
            'unit_code': [f'CSC{str(i).zfill(3)}' for i in range(1, 101)],
            'unit_name': [f'Computer Science Unit {i}' for i in range(1, 101)],
            'lecturer_id': np.random.randint(1, 21, 100),
            'lecturer_name': [f'Lecturer {i}' for i in np.random.randint(1, 21, 100)],
            'venue_id': np.random.randint(1, 11, 100),
            'venue_name': [f'Room {i}' for i in np.random.randint(1, 11, 100)],
            'venue_capacity': np.random.choice([30, 50, 100, 150, 200], 100),
            'student_count': np.random.randint(20, 201, 100),
            'day_of_week': np.random.choice(['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'], 100),
            'start_hour': np.random.randint(7, 19, 100),
            'duration': np.random.choice([1, 2, 3], 100),
            'unit_type': np.random.choice(['lecture', 'lab', 'tutorial'], 100),
            'credit_hours': np.random.choice([2, 3, 4], 100),
            'semester': np.random.choice([1, 2, 3], 100),
            'year_of_study': np.random.choice([1, 2, 3, 4], 100),
            'conflict_score': np.random.uniform(0, 1, 100),
            'success_score': np.random.uniform(0.5, 1, 100)
        }
        
        # Generate start_time and end_time
        base_date = datetime(2024, 1, 1)
        data['start_time'] = [
            base_date + timedelta(days=np.random.randint(0, 90), 
                                  hours=hour) 
            for hour in data['start_hour']
        ]
        data['end_time'] = [
            start + timedelta(hours=duration)
            for start, duration in zip(data['start_time'], data['duration'])
        ]
        
        return pd.DataFrame(data)
    
    def clean_data(self) -> pd.DataFrame:
        """
        Clean and validate the raw data
        
        Returns:
            Cleaned DataFrame
        """
        if self.data is None:
            raise ValueError("No data loaded. Call load_data() first.")
            
        print("Cleaning data...")
        
        # Make a copy
        df = self.data.copy()
        
        # Remove duplicates
        initial_count = len(df)
        df = df.drop_duplicates()
        print(f"Removed {initial_count - len(df)} duplicate records")
        
        # Handle missing values
        missing_counts = df.isnull().sum()
        if missing_counts.sum() > 0:
            print("Missing values found:")
            print(missing_counts[missing_counts > 0])
            
            # Fill missing values based on column type
            for column in df.columns:
                if df[column].dtype == 'object':
                    df[column].fillna('Unknown', inplace=True)
                else:
                    df[column].fillna(df[column].median(), inplace=True)
        
        # Validate data ranges
        df = self._validate_data_ranges(df)
        
        # Remove outliers
        df = self._remove_outliers(df)
        
        print(f"Data cleaning complete. Final records: {len(df)}")
        return df
    
    def _validate_data_ranges(self, df: pd.DataFrame) -> pd.DataFrame:
        """Validate and correct data ranges"""
        # Ensure start_time < end_time
        if 'start_time' in df.columns and 'end_time' in df.columns:
            invalid = df['start_time'] >= df['end_time']
            if invalid.any():
                print(f"Correcting {invalid.sum()} invalid time ranges")
                # Fix: Use loc with proper indexing
                df.loc[invalid, 'end_time'] = df.loc[invalid, 'start_time'] + timedelta(hours=2)
        
        # Ensure student_count <= venue_capacity
        if 'student_count' in df.columns and 'venue_capacity' in df.columns:
            overcrowded = df['student_count'] > df['venue_capacity']
            if overcrowded.any():
                print(f"Found {overcrowded.sum()} overcrowded classes")
                # In production, might flag these for review
        
        # Ensure reasonable duration
        if 'duration' in df.columns:
            invalid_duration = ~df['duration'].between(1, 6)
            if invalid_duration.any():
                print(f"Correcting {invalid_duration.sum()} invalid durations")
                df.loc[invalid_duration, 'duration'] = 2
        
        return df
    
    def _remove_outliers(self, df: pd.DataFrame) -> pd.DataFrame:
        """Remove statistical outliers"""
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        
        for col in numeric_cols:
            if col in ['unit_id', 'lecturer_id', 'venue_id', 'semester', 'year_of_study']:
                continue
                
            Q1 = df[col].quantile(0.25)
            Q3 = df[col].quantile(0.75)
            IQR = Q3 - Q1
            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR
            
            outliers = (df[col] < lower_bound) | (df[col] > upper_bound)
            if outliers.any():
                print(f"Removing {outliers.sum()} outliers from {col}")
                df = df[~outliers]
        
        return df
    
    def engineer_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Create new features for machine learning
        
        Args:
            df: Cleaned DataFrame
            
        Returns:
            DataFrame with engineered features
        """
        print("Engineering features...")
        
        # Make a copy
        df_features = df.copy()
        
        # Temporal features
        if 'start_time' in df_features.columns:
            df_features['hour_of_day'] = df_features['start_time'].dt.hour
            df_features['day_of_week_num'] = df_features['start_time'].dt.dayofweek
            # Fix: Handle isocalendar properly
            df_features['week_of_year'] = df_features['start_time'].dt.isocalendar().week.astype(int)
            df_features['is_morning'] = df_features['hour_of_day'].between(7, 12).astype(int)
            df_features['is_afternoon'] = df_features['hour_of_day'].between(13, 17).astype(int)
            df_features['is_evening'] = df_features['hour_of_day'].between(18, 20).astype(int)
        
        # Capacity utilization
        if 'student_count' in df_features.columns and 'venue_capacity' in df_features.columns:
            df_features['capacity_utilization'] = df_features['student_count'] / df_features['venue_capacity']
            df_features['is_overcrowded'] = (df_features['capacity_utilization'] > 1.0).astype(int)
            df_features['is_underutilized'] = (df_features['capacity_utilization'] < 0.3).astype(int)
        
        # Workload features
        if 'lecturer_id' in df_features.columns and 'duration' in df_features.columns:
            # Calculate lecturer workload
            lecturer_workload = df_features.groupby('lecturer_id')['duration'].sum().reset_index()
            lecturer_workload.columns = ['lecturer_id', 'total_lecturer_hours']
            df_features = df_features.merge(lecturer_workload, on='lecturer_id', how='left')
            
            # Normalize workload
            max_workload = df_features['total_lecturer_hours'].max()
            if max_workload > 0 and max_workload is not None:
                df_features['workload_normalized'] = df_features['total_lecturer_hours'] / max_workload
        
        # Venue utilization features
        if 'venue_id' in df_features.columns and 'duration' in df_features.columns:
            venue_utilization = df_features.groupby('venue_id')['duration'].sum().reset_index()
            venue_utilization.columns = ['venue_id', 'total_venue_hours']
            df_features = df_features.merge(venue_utilization, on='venue_id', how='left')
        
        # Interaction features
        if 'hour_of_day' in df_features.columns and 'day_of_week_num' in df_features.columns:
            df_features['time_slot_complexity'] = df_features['hour_of_day'] * df_features['day_of_week_num']
        
        # Unit complexity score
        complexity_factors = []
        if 'credit_hours' in df_features.columns:
            complexity_factors.append(df_features['credit_hours'])
        if 'duration' in df_features.columns:
            complexity_factors.append(df_features['duration'])
        if 'student_count' in df_features.columns:
            complexity_factors.append(df_features['student_count'] / 50)  # Normalize
        
        if complexity_factors:
            df_features['unit_complexity'] = sum(complexity_factors) / len(complexity_factors)
        
        print(f"Created {len(df_features.columns) - len(df.columns)} new features")
        return df_features
    
    def encode_categorical(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Encode categorical variables
        
        Args:
            df: DataFrame with categorical columns
            
        Returns:
            DataFrame with encoded categorical columns
        """
        print("Encoding categorical variables...")
        
        df_encoded = df.copy()
        categorical_cols = df_encoded.select_dtypes(include=['object']).columns
        
        for col in categorical_cols:
            if col in ['start_time', 'end_time', 'unit_name', 'lecturer_name', 'venue_name']:
                continue
                
            # Use label encoding for ordinal categories
            if col in ['day_of_week', 'unit_type']:
                if col == 'day_of_week':
                    days_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
                    df_encoded[col] = pd.Categorical(df_encoded[col], categories=days_order, ordered=True)
                    df_encoded[f'{col}_encoded'] = df_encoded[col].cat.codes
                elif col == 'unit_type':
                    type_order = ['tutorial', 'lecture', 'lab']
                    df_encoded[col] = pd.Categorical(df_encoded[col], categories=type_order, ordered=True)
                    df_encoded[f'{col}_encoded'] = df_encoded[col].cat.codes
                
                # Store encoder mapping
                self.encoders[col] = {
                    'type': 'label',
                    'mapping': dict(enumerate(df_encoded[col].cat.categories))
                }
                
            # Use one-hot encoding for nominal categories
            else:
                dummies = pd.get_dummies(df_encoded[col], prefix=col, drop_first=True)
                df_encoded = pd.concat([df_encoded, dummies], axis=1)
                self.encoders[col] = {
                    'type': 'onehot',
                    'columns': dummies.columns.tolist()
                }
        
        return df_encoded
    
    def normalize_numerical(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Normalize numerical features
        
        Args:
            df: DataFrame with numerical columns
            
        Returns:
            DataFrame with normalized numerical columns
        """
        print("Normalizing numerical features...")
        
        df_normalized = df.copy()
        numerical_cols = df_normalized.select_dtypes(include=[np.number]).columns
        
        # Exclude ID columns and already normalized features
        exclude_cols = ['unit_id', 'lecturer_id', 'venue_id', 'success_score', 'conflict_score']
        numerical_cols = [col for col in numerical_cols if col not in exclude_cols and not col.endswith('_encoded')]
        
        # Store normalization parameters
        self.normalization_params = {}
        
        for col in numerical_cols:
            # Skip if all values are the same
            if df_normalized[col].std() == 0:
                continue
                
            # Min-max normalization
            min_val = df_normalized[col].min()
            max_val = df_normalized[col].max()
            
            if max_val > min_val:  # Avoid division by zero
                df_normalized[f'{col}_normalized'] = (df_normalized[col] - min_val) / (max_val - min_val)
                
                # Store parameters
                self.normalization_params[col] = {
                    'min': float(min_val),
                    'max': float(max_val),
                    'method': 'minmax'
                }
        
        return df_normalized
    
    def prepare_training_data(self, target_column: str = 'success_score') -> Tuple[pd.DataFrame, pd.Series]:
        """
        Prepare final training data
        
        Args:
            target_column: Column to use as target variable
            
        Returns:
            Tuple of (features, labels)
        """
        if self.data is None:
            raise ValueError("No data loaded. Call load_data() first.")
        
        # Full preprocessing pipeline
        df_clean = self.clean_data()
        df_features = self.engineer_features(df_clean)
        df_encoded = self.encode_categorical(df_features)
        df_normalized = self.normalize_numerical(df_encoded)
        
        # Select feature columns
        feature_columns = []
        
        # Add encoded columns
        feature_columns.extend([col for col in df_normalized.columns if col.endswith('_encoded')])
        
        # Add normalized columns
        feature_columns.extend([col for col in df_normalized.columns if col.endswith('_normalized')])
        
        # Add boolean flag columns
        flag_cols = [col for col in df_normalized.columns if any(x in col for x in ['_is_', '_has_', 'is_', 'has_'])]
        for col in flag_cols:
            if col not in feature_columns:
                feature_columns.append(col)
        
        # Add one-hot encoded columns
        for col, encoder_info in self.encoders.items():
            if encoder_info['type'] == 'onehot':
                for encoded_col in encoder_info['columns']:
                    if encoded_col not in feature_columns:
                        feature_columns.append(encoded_col)
        
        # Ensure target column exists
        if target_column not in df_normalized.columns:
            raise ValueError(f"Target column '{target_column}' not found in data")
        
        # Remove any feature columns that might be the target
        feature_columns = [col for col in feature_columns if col != target_column]
        
        self.feature_columns = feature_columns
        self.label_columns = [target_column]
        
        # Create feature matrix and labels
        X = df_normalized[feature_columns].copy()
        y = df_normalized[target_column].copy()
        
        self.processed_data = df_normalized
        
        print(f"Prepared training data with {X.shape[1]} features and {X.shape[0]} samples")
        print(f"Feature columns: {feature_columns[:5]}...")  # Show first 5
        
        return X, y
    
    def save_preprocessed_data(self, output_path: str):
        """
        Save preprocessed data and preprocessing artifacts
        
        Args:
            output_path: Path to save preprocessed data
        """
        if self.processed_data is None:
            raise ValueError("No processed data available. Call prepare_training_data() first.")
        
        # Create output directory if it doesn't exist
        os.makedirs(output_path, exist_ok=True)
        
        # Save processed data
        self.processed_data.to_csv(f"{output_path}/processed_data.csv", index=False)
        
        # Save preprocessing artifacts
        artifacts = {
            'encoders': self.encoders,
            'normalization_params': self.normalization_params,
            'feature_columns': self.feature_columns,
            'label_columns': self.label_columns
        }
        
        with open(f"{output_path}/preprocessing_artifacts.pkl", 'wb') as f:
            pickle.dump(artifacts, f)
        
        print(f"Saved preprocessed data to {output_path}/")
        print(f"  - processed_data.csv")
        print(f"  - preprocessing_artifacts.pkl")
    
    def load_preprocessing_artifacts(self, artifacts_path: str):
        """
        Load preprocessing artifacts for inference
        
        Args:
            artifacts_path: Path to preprocessing artifacts file
        """
        with open(artifacts_path, 'rb') as f:
            artifacts = pickle.load(f)
        
        self.encoders = artifacts['encoders']
        self.normalization_params = artifacts['normalization_params']
        self.feature_columns = artifacts['feature_columns']
        self.label_columns = artifacts['label_columns']
        
        print(f"Loaded preprocessing artifacts from {artifacts_path}")

def main():
    """Main execution function"""
    # Configuration
    DATA_PATH = "data/raw_timetable_data.csv"  # Update with actual path
    OUTPUT_PATH = "ai_training/data/processed"
    
    # Create output directory
    import os
    os.makedirs(OUTPUT_PATH, exist_ok=True)
    
    # Initialize preprocessor
    preprocessor = TimetableDataPreprocessor(DATA_PATH)
    
    try:
        # Load data
        preprocessor.load_data()
        
        # Prepare training data
        X, y = preprocessor.prepare_training_data()
        
        # Save processed data
        preprocessor.save_preprocessed_data(OUTPUT_PATH)
        
        # Display sample of processed data
        print("\nSample of processed features:")
        print(X.head())
        print(f"\nSample of target values:")
        print(y.head())
        
        print(f"\nData preprocessing completed successfully!")
        print(f"Features shape: {X.shape}")
        print(f"Target shape: {y.shape}")
        
    except Exception as e:
        print(f"Error during data preprocessing: {str(e)}")
        raise

if __name__ == "__main__":
    main()