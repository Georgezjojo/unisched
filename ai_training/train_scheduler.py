#!/usr/bin/env python3
"""
AI Scheduler Model Training
Trains machine learning models for timetable optimization
"""

import pandas as pd
import numpy as np
import pickle
import json
from datetime import datetime
from typing import Dict, List, Tuple, Any, Optional, TYPE_CHECKING, cast
import warnings
warnings.filterwarnings('ignore')

# Type aliases for better readability
from pandas import DataFrame, Series

# Machine Learning imports (loaded dynamically to avoid static import resolution errors)
SKLEARN_AVAILABLE = False
try:
    import importlib

    _model_selection = importlib.import_module('sklearn.model_selection')
    train_test_split = _model_selection.train_test_split
    cross_val_score = _model_selection.cross_val_score
    GridSearchCV = _model_selection.GridSearchCV

    _ensemble = importlib.import_module('sklearn.ensemble')
    RandomForestRegressor = _ensemble.RandomForestRegressor
    GradientBoostingRegressor = _ensemble.GradientBoostingRegressor

    _linear = importlib.import_module('sklearn.linear_model')
    LinearRegression = _linear.LinearRegression
    Ridge = _linear.Ridge

    _svm = importlib.import_module('sklearn.svm')
    SVR = _svm.SVR

    _nn = importlib.import_module('sklearn.neural_network')
    MLPRegressor = _nn.MLPRegressor

    _metrics = importlib.import_module('sklearn.metrics')
    mean_squared_error = _metrics.mean_squared_error
    mean_absolute_error = _metrics.mean_absolute_error
    r2_score = _metrics.r2_score

    _preproc = importlib.import_module('sklearn.preprocessing')
    StandardScaler = _preproc.StandardScaler

    _ensemble_extra = importlib.import_module('sklearn.ensemble')
    VotingRegressor = _ensemble_extra.VotingRegressor
    
    SKLEARN_AVAILABLE = True
except Exception as e:
    print(f"scikit-learn import warning: {e}")
    print("Install with 'pip install scikit-learn' to enable model training and evaluation.")
    # Provide fallbacks to avoid NameError elsewhere in the code when sklearn is absent
    train_test_split = None
    cross_val_score = None
    GridSearchCV = None
    RandomForestRegressor = None
    GradientBoostingRegressor = None
    LinearRegression = None
    Ridge = None
    SVR = None
    MLPRegressor = None
    mean_squared_error = None
    mean_absolute_error = None
    r2_score = None
    StandardScaler = None
    VotingRegressor = None

# XGBoost import
XGB_AVAILABLE = False
try:
    import importlib
    xgb = importlib.import_module('xgboost')
    XGB_AVAILABLE = True
except Exception:
    xgb = None
    print("xgboost not available. XGBoost models will be disabled (install with 'pip install xgboost').")

# LightGBM import
LGB_AVAILABLE = False
try:
    import importlib
    lgb = importlib.import_module('lightgbm')
    LGB_AVAILABLE = True
except Exception:
    lgb = None
    print("lightgbm not available. LightGBM models will be disabled (install with 'pip install lightgbm').")

# Deep Learning imports
TF_AVAILABLE = False
try:
    import importlib
    tf = importlib.import_module('tensorflow')
    keras = getattr(tf, 'keras', None)
    if keras is not None:
        layers = getattr(keras, 'layers', None)
        models_mod = getattr(keras, 'models', None)
        callbacks_mod = getattr(keras, 'callbacks', None)
        TF_AVAILABLE = True
    else:
        layers = models_mod = callbacks_mod = None
        print("TensorFlow installed but keras submodules not found; deep learning models will be disabled.")
except Exception:
    tf = None
    keras = None
    layers = None
    models_mod = None
    callbacks_mod = None
    print("TensorFlow not available. Deep learning models will be disabled.")


class TimetableModelTrainer:
    """Trains machine learning models for timetable optimization"""
    
    def __init__(self, data_path: Optional[str] = None):
        """
        Initialize the model trainer
        
        Args:
            data_path: Path to preprocessed data
        """
        self.data_path = data_path
        self.X: Optional[DataFrame] = None
        self.y: Optional[Series] = None
        self.X_train: Optional[np.ndarray] = None
        self.X_test: Optional[np.ndarray] = None
        self.y_train: Optional[np.ndarray] = None
        self.y_test: Optional[np.ndarray] = None
        self.models: Dict[str, Any] = {}
        self.best_model: Any = None
        self.best_model_name: Optional[str] = None
        self.scaler = StandardScaler() if StandardScaler else None
        self.results: Dict[str, Dict[str, float]] = {}
        
    def load_data(self, data_path: Optional[str] = None) -> Tuple[DataFrame, Series]:
        """
        Load preprocessed data
        
        Args:
            data_path: Path to preprocessed data CSV
            
        Returns:
            Tuple of (features, labels)
        """
        if data_path:
            self.data_path = data_path
            
        if not self.data_path:
            raise ValueError("No data path provided")
            
        print(f"Loading preprocessed data from {self.data_path}")
        
        # Load data
        data = pd.read_csv(self.data_path)
        
        # Load preprocessing artifacts
        artifacts_path = self.data_path.replace('processed_data.csv', 'preprocessing_artifacts.pkl')
        try:
            with open(artifacts_path, 'rb') as f:
                artifacts = pickle.load(f)
        except FileNotFoundError:
            raise FileNotFoundError(f"Artifacts file not found: {artifacts_path}")
        
        # Extract features and labels
        feature_columns = artifacts.get('feature_columns', [])
        label_columns = artifacts.get('label_columns', [])
        
        if not feature_columns:
            raise ValueError("No feature columns found in artifacts")
            
        self.X = data[feature_columns].copy()
        self.y = data[label_columns[0]].copy() if label_columns else None
        
        if self.y is None:
            raise ValueError("No label columns found in artifacts")
        
        if self.X is None:
            raise ValueError("No features loaded from data")
        
        print(f"Loaded {len(self.X)} samples with {len(feature_columns)} features")
        print(f"Feature columns: {feature_columns[:5]}...")  # Show first 5
        
        return self.X, self.y
    
    def split_data(self, test_size: float = 0.2, random_state: int = 42):
        """
        Split data into training and testing sets
        
        Args:
            test_size: Proportion of data to use for testing
            random_state: Random seed for reproducibility
        """
        if self.X is None or self.y is None:
            raise ValueError("No data loaded. Call load_data() first.")
        
        if train_test_split is None:
            raise ImportError("scikit-learn not available. Install with 'pip install scikit-learn'.")
            
        # Scale features
        if self.scaler:
            self.X_scaled = self.scaler.fit_transform(self.X)
        else:
            self.X_scaled = self.X.values
            
        # Split data
        self.X_train, self.X_test, self.y_train, self.y_test = train_test_split(
            self.X_scaled, self.y, test_size=test_size, random_state=random_state
        )
        
        print(f"Data split:")
        if self.X_train is not None:
            print(f"  Training set: {len(self.X_train)} samples")
        if self.X_test is not None:
            print(f"  Testing set: {len(self.X_test)} samples")
    
    def train_linear_models(self):
        """Train linear regression models"""
        if not SKLEARN_AVAILABLE:
            print("scikit-learn not available. Skipping linear models.")
            return
            
        print("\n" + "="*50)
        print("Training Linear Models")
        print("="*50)
        
        # Linear Regression
        print("\n1. Linear Regression")
        if LinearRegression:
            lr_model = LinearRegression()
            lr_model.fit(self.X_train, self.y_train)
            self.models['linear_regression'] = lr_model
            self._evaluate_model('linear_regression', lr_model)
        
        # Ridge Regression
        print("\n2. Ridge Regression")
        if Ridge:
            ridge_model = Ridge(alpha=1.0)
            ridge_model.fit(self.X_train, self.y_train)
            self.models['ridge'] = ridge_model
            self._evaluate_model('ridge', ridge_model)
    
    def train_tree_models(self):
        """Train tree-based ensemble models"""
        if not SKLEARN_AVAILABLE:
            print("scikit-learn not available. Skipping tree models.")
            return
            
        print("\n" + "="*50)
        print("Training Tree-Based Models")
        print("="*50)
        
        # Random Forest
        print("\n1. Random Forest Regressor")
        if RandomForestRegressor:
            rf_model = RandomForestRegressor(
                n_estimators=100,
                max_depth=10,
                min_samples_split=5,
                random_state=42,
                n_jobs=-1
            )
            rf_model.fit(self.X_train, self.y_train)
            self.models['random_forest'] = rf_model
            self._evaluate_model('random_forest', rf_model)
        
        # Gradient Boosting
        print("\n2. Gradient Boosting Regressor")
        if GradientBoostingRegressor:
            gb_model = GradientBoostingRegressor(
                n_estimators=100,
                learning_rate=0.1,
                max_depth=5,
                random_state=42
            )
            gb_model.fit(self.X_train, self.y_train)
            self.models['gradient_boosting'] = gb_model
            self._evaluate_model('gradient_boosting', gb_model)
        
        # XGBoost
        if XGB_AVAILABLE and xgb is not None:
            print("\n3. XGBoost Regressor")
            try:
                xgb_model = xgb.XGBRegressor(
                    n_estimators=100,
                    learning_rate=0.1,
                    max_depth=6,
                    random_state=42,
                    n_jobs=-1
                )
                xgb_model.fit(self.X_train, self.y_train)
                self.models['xgboost'] = xgb_model
                self._evaluate_model('xgboost', xgb_model)
            except Exception as e:
                print(f"XGBoost training failed: {e}")
        else:
            print("\n3. XGBoost not available (install with 'pip install xgboost')")
        
        # LightGBM
        if LGB_AVAILABLE and lgb is not None:
            print("\n4. LightGBM Regressor")
            try:
                lgb_model = lgb.LGBMRegressor(
                    n_estimators=100,
                    learning_rate=0.1,
                    max_depth=-1,
                    random_state=42,
                    n_jobs=-1
                )
                lgb_model.fit(self.X_train, self.y_train)
                self.models['lightgbm'] = lgb_model
                self._evaluate_model('lightgbm', lgb_model)
            except Exception as e:
                print(f"LightGBM training failed: {e}")
        else:
            print("\n4. LightGBM not available (install with 'pip install lightgbm')")
    
    def train_svm(self):
        """Train Support Vector Machine models"""
        if not SKLEARN_AVAILABLE or SVR is None:
            print("scikit-learn not available. Skipping SVM.")
            return
            
        print("\n" + "="*50)
        print("Training Support Vector Machine")
        print("="*50)
        
        # Use smaller dataset for SVM due to computational complexity
        if self.X_train is None or self.y_train is None:
            return
            
        if len(self.X_train) > 10000:
            print("Using subset for SVM training (computational efficiency)")
            X_train_svm = self.X_train[:5000]
            y_train_svm = self.y_train[:5000]
        else:
            X_train_svm = self.X_train
            y_train_svm = self.y_train
        
        svm_model = SVR(kernel='rbf', C=1.0, epsilon=0.1)
        svm_model.fit(X_train_svm, y_train_svm)
        self.models['svm'] = svm_model
        self._evaluate_model('svm', svm_model)
    
    def train_neural_network(self):
        """Train neural network models"""
        if not TF_AVAILABLE:
            print("TensorFlow not available. Skipping neural network training.")
            return
        
        if self.X_train is None or self.y_train is None:
            print("Training data not loaded. Call split_data() first.")
            return
            
        print("\n" + "="*50)
        print("Training Neural Network")
        print("="*50)
        
        # Simple MLP
        if SKLEARN_AVAILABLE and MLPRegressor is not None:
            print("\n1. Multi-Layer Perceptron (MLP)")
            mlp_model = MLPRegressor(
                hidden_layer_sizes=(100, 50),
                activation='relu',
                solver='adam',
                max_iter=500,
                random_state=42
            )
            mlp_model.fit(self.X_train, self.y_train)
            self.models['mlp'] = mlp_model
            self._evaluate_model('mlp', mlp_model)
        
        # Deep Neural Network with TensorFlow/Keras
        if models_mod is not None and layers is not None and callbacks_mod is not None:
            print("\n2. Deep Neural Network (TensorFlow)")
            
            # Build model
            model = models_mod.Sequential([
                layers.Dense(128, activation='relu', input_shape=(self.X_train.shape[1],)),
                layers.Dropout(0.2),
                layers.Dense(64, activation='relu'),
                layers.Dropout(0.2),
                layers.Dense(32, activation='relu'),
                layers.Dense(1)
            ])
            
            # Compile model
            model.compile(
                optimizer='adam',
                loss='mse',
                metrics=['mae', 'mse']
            )
            
            # Callbacks
            callbacks_list = [
                callbacks_mod.EarlyStopping(patience=10, restore_best_weights=True),
                callbacks_mod.ReduceLROnPlateau(factor=0.5, patience=5)
            ]
            
            # Train model
            history = model.fit(
                self.X_train, self.y_train,
                epochs=100,
                batch_size=32,
                validation_split=0.2,
                callbacks=callbacks_list,
                verbose=0
            )
            
            self.models['dnn'] = model
            self._evaluate_model('dnn', model)
            
            # Plot training history
            self._plot_training_history(history)
    
    def _evaluate_model(self, model_name: str, model: Any):
        """
        Evaluate a trained model
        
        Args:
            model_name: Name of the model
            model: Trained model object
        """
        if self.X_train is None or self.X_test is None or self.y_train is None or self.y_test is None:
            return
            
        if mean_squared_error is None or mean_absolute_error is None or r2_score is None:
            print("  Metrics functions not available")
            return
            
        # Make predictions
        y_pred_train = model.predict(self.X_train)
        y_pred_test = model.predict(self.X_test)
        
        # Calculate metrics
        metrics = {
            'train_mse': float(mean_squared_error(self.y_train, y_pred_train)),
            'test_mse': float(mean_squared_error(self.y_test, y_pred_test)),
            'train_mae': float(mean_absolute_error(self.y_train, y_pred_train)),
            'test_mae': float(mean_absolute_error(self.y_test, y_pred_test)),
            'train_r2': float(r2_score(self.y_train, y_pred_train)),
            'test_r2': float(r2_score(self.y_test, y_pred_test))
        }
        
        # Store results
        self.results[model_name] = metrics
        
        # Print results
        print(f"  Training MSE: {metrics['train_mse']:.4f}")
        print(f"  Testing MSE:  {metrics['test_mse']:.4f}")
        print(f"  Training MAE: {metrics['train_mae']:.4f}")
        print(f"  Testing MAE:  {metrics['test_mae']:.4f}")
        print(f"  Training R²:  {metrics['train_r2']:.4f}")
        print(f"  Testing R²:   {metrics['test_r2']:.4f}")
        
        # Cross-validation scores
        if cross_val_score is not None and model_name not in ['dnn', 'svm']:
            try:
                cv_scores = cross_val_score(model, self.X, self.y, cv=5, scoring='r2')
                print(f"  Cross-val R²:  {cv_scores.mean():.4f} (+/- {cv_scores.std() * 2:.4f})")
            except Exception as e:
                print(f"  Cross-validation skipped: {e}")
    
    def _plot_training_history(self, history):
        """Plot training history for neural networks"""
        try:
            import matplotlib.pyplot as plt
            
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4))
            
            # Plot loss
            if hasattr(history, 'history'):
                ax1.plot(history.history['loss'], label='Training Loss')
                ax1.plot(history.history['val_loss'], label='Validation Loss')
                ax1.set_title('Model Loss')
                ax1.set_xlabel('Epoch')
                ax1.set_ylabel('Loss')
                ax1.legend()
                ax1.grid(True)
                
                # Plot MAE
                if 'mae' in history.history:
                    ax2.plot(history.history['mae'], label='Training MAE')
                    ax2.plot(history.history['val_mae'], label='Validation MAE')
                    ax2.set_title('Model MAE')
                    ax2.set_xlabel('Epoch')
                    ax2.set_ylabel('MAE')
                    ax2.legend()
                    ax2.grid(True)
                
                plt.tight_layout()
                plt.savefig('ai_training/models/training_history.png')
                plt.close()
                
                print("  Training history plot saved to 'ai_training/models/training_history.png'")
        except Exception as e:
            print(f"  Could not plot training history: {e}")
    
    def hyperparameter_tuning(self, model_name: str = 'random_forest'):
        """
        Perform hyperparameter tuning for a specific model
        
        Args:
            model_name: Name of model to tune
        """
        if GridSearchCV is None:
            print("GridSearchCV not available")
            return
            
        print(f"\nPerforming hyperparameter tuning for {model_name}")
        
        # Define parameter grids for different models
        param_grids = {
            'random_forest': {
                'n_estimators': [50, 100, 200],
                'max_depth': [5, 10, 15, None],
                'min_samples_split': [2, 5, 10]
            },
            'gradient_boosting': {
                'n_estimators': [50, 100, 200],
                'learning_rate': [0.01, 0.1, 0.2],
                'max_depth': [3, 5, 7]
            },
            'xgboost': {
                'n_estimators': [50, 100, 200],
                'learning_rate': [0.01, 0.1, 0.2],
                'max_depth': [3, 6, 9]
            }
        }
        
        if model_name not in param_grids:
            print(f"No parameter grid defined for {model_name}")
            return
        
        # Get base model
        if model_name == 'random_forest' and RandomForestRegressor:
            base_model = RandomForestRegressor(random_state=42, n_jobs=-1)
        elif model_name == 'gradient_boosting' and GradientBoostingRegressor:
            base_model = GradientBoostingRegressor(random_state=42)
        elif model_name == 'xgboost' and XGB_AVAILABLE and xgb is not None:
            base_model = xgb.XGBRegressor(random_state=42, n_jobs=-1)
        else:
            return
        
        # Perform grid search
        grid_search = GridSearchCV(
            base_model,
            param_grids[model_name],
            cv=3,
            scoring='r2',
            n_jobs=-1,
            verbose=1
        )
        
        grid_search.fit(self.X_train, self.y_train)
        
        # Update model with best parameters
        self.models[f'{model_name}_tuned'] = grid_search.best_estimator_
        
        # Evaluate tuned model
        print(f"\nBest parameters for {model_name}:")
        for param, value in grid_search.best_params_.items():
            print(f"  {param}: {value}")
        
        self._evaluate_model(f'{model_name}_tuned', grid_search.best_estimator_)
    
    def select_best_model(self) -> Tuple[Optional[str], Optional[Any]]:
        """
        Select the best performing model based on test R² score
        
        Returns:
            Tuple of (best_model_name, best_model)
        """
        if not self.results:
            raise ValueError("No models trained. Call training methods first.")
        
        # Find model with highest test R² score
        best_score = -float('inf')
        best_model_name = None
        
        for model_name, metrics in self.results.items():
            if metrics['test_r2'] > best_score:
                best_score = metrics['test_r2']
                best_model_name = model_name
        
        self.best_model_name = best_model_name
        self.best_model = self.models.get(best_model_name) if best_model_name else None
        
        print("\n" + "="*50)
        print(f"BEST MODEL: {best_model_name}")
        print(f"Test R² Score: {best_score:.4f}")
        print("="*50)
        
        return best_model_name, self.best_model
    
    def save_models(self, output_path: str = "ai_training/models"):
        """
        Save trained models and results
        
        Args:
            output_path: Path to save models
        """
        import os
        import importlib
        
        # Try to import joblib, fallback to pickle
        joblib = None
        try:
            joblib = importlib.import_module('joblib')
        except ImportError:
            import pickle
            print("joblib not available; falling back to pickle for model serialization.")
        
        # Create output directory
        os.makedirs(output_path, exist_ok=True)
        
        # Save each model
        for model_name, model in self.models.items():
            if model is None:
                continue
                
            if model_name == 'dnn' and TF_AVAILABLE:
                # Save TensorFlow model
                try:
                    model.save(f"{output_path}/{model_name}.h5")
                except Exception as e:
                    print(f"  Failed to save {model_name}: {e}")
            else:
                # Save sklearn models
                try:
                    if joblib:
                        joblib.dump(model, f"{output_path}/{model_name}.pkl")
                    else:
                        with open(f"{output_path}/{model_name}.pkl", 'wb') as f:
                            pickle.dump(model, f)
                except Exception as e:
                    print(f"  Failed to save {model_name}: {e}")
        
        # Save scaler
        if self.scaler:
            try:
                if joblib:
                    joblib.dump(self.scaler, f"{output_path}/scaler.pkl")
                else:
                    with open(f"{output_path}/scaler.pkl", 'wb') as f:
                        pickle.dump(self.scaler, f)
            except Exception as e:
                print(f"  Failed to save scaler: {e}")
        
        # Save results
        if self.results:
            results_df = pd.DataFrame(self.results).T
            results_df.to_csv(f"{output_path}/model_results.csv")
        
        # Save best model info
        best_model_info = {
            'best_model': self.best_model_name,
            'timestamp': datetime.now().isoformat(),
            'feature_count': self.X.shape[1] if self.X is not None else 0,
            'sample_count': len(self.X) if self.X is not None else 0
        }
        
        with open(f"{output_path}/best_model_info.json", 'w') as f:
            json.dump(best_model_info, f, indent=2)
        
        print(f"\nSaved models and results to {output_path}/")
        print(f"  - {len(self.models)} model files (.pkl/.h5)")
        print(f"  - scaler.pkl")
        print(f"  - model_results.csv")
        print(f"  - best_model_info.json")
    
    def create_ensemble(self):
        """Create ensemble model from best individual models"""
        if VotingRegressor is None:
            print("VotingRegressor not available")
            return
            
        print("\n" + "="*50)
        print("Creating Ensemble Model")
        print("="*50)
        
        # Select top 3 models based on test R²
        sorted_models = sorted(
            self.results.items(),
            key=lambda x: x[1]['test_r2'],
            reverse=True
        )[:3]
        
        # Create voting regressor
        estimators = []
        for model_name, _ in sorted_models:
            if model_name in self.models and self.models[model_name] is not None:
                estimators.append((model_name, self.models[model_name]))
        
        if len(estimators) >= 2:
            ensemble = VotingRegressor(estimators=estimators)
            ensemble.fit(self.X_train, self.y_train)
            
            self.models['ensemble'] = ensemble
            self._evaluate_model('ensemble', ensemble)
        else:
            print("Need at least 2 models for ensemble")
    
    def feature_importance_analysis(self):
        """Analyze feature importance for tree-based models"""
        print("\n" + "="*50)
        print("Feature Importance Analysis")
        print("="*50)
        
        if self.X is None:
            return
            
        # Check for tree-based models
        tree_models = ['random_forest', 'gradient_boosting', 'xgboost', 'lightgbm']
        available_models = [m for m in tree_models if m in self.models and hasattr(self.models[m], 'feature_importances_')]
        
        if not available_models:
            print("No tree-based models available for feature importance analysis")
            return
        
        # Get feature names
        feature_names = list(self.X.columns) if hasattr(self.X, 'columns') else [f'feature_{i}' for i in range(self.X.shape[1])]
        
        for model_name in available_models:
            model = self.models[model_name]
            
            if hasattr(model, 'feature_importances_'):
                importances = model.feature_importances_
                
                # Sort features by importance
                indices = np.argsort(importances)[::-1]
                
                print(f"\nTop 10 features for {model_name}:")
                for i in range(min(10, len(feature_names))):
                    print(f"  {i+1:2d}. {feature_names[indices[i]]:30s} {importances[indices[i]]:.4f}")
    
    def train_all_models(self):
        """Train all available models"""
        print("Starting comprehensive model training...")
        
        # Split data if not already done
        if self.X_train is None:
            self.split_data()
        
        # Train all model types
        self.train_linear_models()
        self.train_tree_models()
        self.train_svm()
        self.train_neural_network()
        
        # Optional: Hyperparameter tuning
        self.hyperparameter_tuning('random_forest')
        
        # Create ensemble
        self.create_ensemble()
        
        # Analyze feature importance
        self.feature_importance_analysis()
        
        # Select best model
        self.select_best_model()


def main():
    """Main execution function"""
    # Configuration
    DATA_PATH = "ai_training/data/processed/processed_data.csv"
    MODELS_PATH = "ai_training/models"
    
    # Initialize trainer
    trainer = TimetableModelTrainer(DATA_PATH)
    
    if not SKLEARN_AVAILABLE:
        raise ImportError("scikit-learn is required but not installed; install it with 'pip install scikit-learn' and retry.")
    
    try:
        # Load data
        trainer.load_data()
        
        # Train all models
        trainer.train_all_models()
        
        # Save models
        trainer.save_models(MODELS_PATH)
        
        # Summary report
        print("\n" + "="*60)
        print("TRAINING COMPLETE - SUMMARY REPORT")
        print("="*60)
        
        # Load and display results
        try:
            results_df = pd.read_csv(f"{MODELS_PATH}/model_results.csv", index_col=0)
            print("\nModel Performance Summary (sorted by Test R²):")
            print(results_df.sort_values('test_r2', ascending=False)[['test_r2', 'test_mse', 'test_mae']].to_string())
        except (FileNotFoundError, pd.errors.EmptyDataError):
            print("\nNo results file found")
        
        # Load best model info
        try:
            with open(f"{MODELS_PATH}/best_model_info.json", 'r') as f:
                best_info = json.load(f)
            
            print(f"\nBest Model: {best_info.get('best_model', 'Unknown')}")
            print(f"Training completed at: {best_info.get('timestamp', 'Unknown')}")
            print(f"Dataset: {best_info.get('sample_count', 0)} samples, {best_info.get('feature_count', 0)} features")
        except FileNotFoundError:
            print("\nNo best model info file found")
        
        print(f"\nAll models saved to: {MODELS_PATH}")
        
    except Exception as e:
        print(f"Error during model training: {str(e)}")
        raise


if __name__ == "__main__":
    main()