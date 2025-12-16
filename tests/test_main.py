"""
Unit Tests for ShieldRetail API
Tests backend ML pipeline and API endpoints
"""

import pytest
from fastapi.testclient import TestClient
from main import (
    app, 
    calculate_features, 
    train_anomaly_model,
    estimate_loss,
    get_recommendations,
    AUTHORIZED_USERS
)
import pandas as pd
import numpy as np
import io

# Test client
client = TestClient(app)

# Test credentials
VALID_AUTH = ("admin@shieldretail.co.za", "Admin123!")
INVALID_AUTH = ("invalid@user.com", "wrongpassword")


class TestAuthentication:
    """Test authentication and authorization"""
    
    def test_health_endpoint_no_auth(self):
        """Health endpoint should work without auth"""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
    
    def test_protected_endpoint_no_auth(self):
        """Protected endpoints should require auth"""
        response = client.get("/status/test-job-id")
        assert response.status_code == 401
    
    def test_protected_endpoint_invalid_auth(self):
        """Invalid credentials should be rejected"""
        response = client.get("/status/test-job-id", auth=INVALID_AUTH)
        assert response.status_code == 401
    
    def test_protected_endpoint_valid_auth(self):
        """Valid credentials should be accepted"""
        response = client.get("/status/nonexistent-job", auth=VALID_AUTH)
        # 404 means auth passed, job not found
        assert response.status_code == 404


class TestDataUpload:
    """Test CSV upload functionality"""
    
    def test_upload_valid_csv(self):
        """Upload valid CSV with required columns"""
        data = {
            'store_id': ['JHB-001', 'JHB-001', 'CPT-002'],
            'sku': ['SKU-001', 'SKU-002', 'SKU-001'],
            'quantity': [5, 3, 2],
            'amount': [1500.00, 900.00, 600.00],
            'transaction_type': ['sale', 'sale', 'return']
        }
        df = pd.DataFrame(data)
        csv_buffer = io.StringIO()
        df.to_csv(csv_buffer, index=False)
        csv_buffer.seek(0)
        
        files = {'file': ('test.csv', csv_buffer, 'text/csv')}
        response = client.post("/upload", files=files, auth=VALID_AUTH)
        
        assert response.status_code == 200
        json_response = response.json()
        assert "job_id" in json_response
        assert json_response["status"] == "processing"
    
    def test_upload_invalid_csv_schema(self):
        """Upload CSV with missing required columns"""
        data = {
            'store_id': ['JHB-001'],
            'invalid_column': ['value']
        }
        df = pd.DataFrame(data)
        csv_buffer = io.StringIO()
        df.to_csv(csv_buffer, index=False)
        csv_buffer.seek(0)
        
        files = {'file': ('test.csv', csv_buffer, 'text/csv')}
        response = client.post("/upload", files=files, auth=VALID_AUTH)
        
        assert response.status_code == 400
    
    def test_upload_no_file(self):
        """Upload without file should fail"""
        response = client.post("/upload", auth=VALID_AUTH)
        assert response.status_code == 422  # Unprocessable Entity


class TestFeatureEngineering:
    """Test ML feature calculation"""
    
    def test_calculate_basic_features(self):
        """Test basic feature calculations"""
        data = {
            'store_id': ['S1', 'S1', 'S1', 'S1'],
            'sku': ['SKU1', 'SKU1', 'SKU1', 'SKU1'],
            'quantity': [5, 3, 4, 2],
            'amount': [100, 60, 80, 40],
            'transaction_type': ['sale', 'sale', 'return', 'sale']
        }
        df = pd.DataFrame(data)
        
        features = calculate_features(df)
        
        assert len(features) == 1  # One store-SKU combination
        assert 'return_rate' in features.columns
        assert 'avg_qty_per_txn' in features.columns
        assert features.iloc[0]['txn_count'] == 4
        assert features.iloc[0]['return_count'] == 1
    
    def test_return_rate_calculation(self):
        """Test return rate feature"""
        data = {
            'store_id': ['S1'] * 10,
            'sku': ['SKU1'] * 10,
            'quantity': [1] * 10,
            'amount': [100] * 10,
            'transaction_type': ['sale'] * 8 + ['return'] * 2
        }
        df = pd.DataFrame(data)
        
        features = calculate_features(df)
        
        # 2 returns out of 10 transactions = 20%
        assert features.iloc[0]['return_rate'] == pytest.approx(0.2, rel=0.01)
    
    def test_multiple_stores_skus(self):
        """Test feature calculation for multiple stores and SKUs"""
        data = {
            'store_id': ['S1', 'S1', 'S2', 'S2'],
            'sku': ['SKU1', 'SKU2', 'SKU1', 'SKU2'],
            'quantity': [5, 3, 4, 2],
            'amount': [100, 60, 80, 40],
            'transaction_type': ['sale', 'sale', 'sale', 'return']
        }
        df = pd.DataFrame(data)
        
        features = calculate_features(df)
        
        # Should have 4 rows (2 stores × 2 SKUs)
        assert len(features) == 4


class TestAnomalyDetection:
    """Test ML model training and prediction"""
    
    def test_model_training(self):
        """Test IsolationForest model training"""
        # Generate sample features
        np.random.seed(42)
        data = {
            'store_id': [f'S{i}' for i in range(100)],
            'sku': [f'SKU{i}' for i in range(100)],
            'total_qty': np.random.randint(10, 100, 100),
            'qty_std': np.random.uniform(1, 10, 100),
            'txn_count': np.random.randint(5, 50, 100),
            'total_amount': np.random.uniform(1000, 10000, 100),
            'return_count': np.random.randint(0, 10, 100)
        }
        df = pd.DataFrame(data)
        
        # Add derived features
        df['return_rate'] = df['return_count'] / df['txn_count']
        df['avg_qty_per_txn'] = df['total_qty'] / df['txn_count']
        df['qty_volatility'] = df['qty_std'] / (df['total_qty'] + 1)
        
        model, scaler, features, feature_cols = train_anomaly_model(df)
        
        assert model is not None
        assert scaler is not None
        assert 'risk_score' in features.columns
        assert len(feature_cols) == 7
        
        # Risk scores should be between 0 and 1
        assert features['risk_score'].min() >= 0
        assert features['risk_score'].max() <= 1
    
    def test_risk_score_distribution(self):
        """Test that risk scores have reasonable distribution"""
        np.random.seed(42)
        data = {
            'store_id': [f'S{i}' for i in range(100)],
            'sku': [f'SKU{i}' for i in range(100)],
            'total_qty': np.random.randint(10, 100, 100),
            'qty_std': np.random.uniform(1, 10, 100),
            'txn_count': np.random.randint(5, 50, 100),
            'total_amount': np.random.uniform(1000, 10000, 100),
            'return_count': np.random.randint(0, 10, 100)
        }
        df = pd.DataFrame(data)
        df['return_rate'] = df['return_count'] / df['txn_count']
        df['avg_qty_per_txn'] = df['total_qty'] / df['txn_count']
        df['qty_volatility'] = df['qty_std'] / (df['total_qty'] + 1)
        
        model, scaler, features, feature_cols = train_anomaly_model(df)
        
        # Check distribution
        mean_risk = features['risk_score'].mean()
        assert 0.3 <= mean_risk <= 0.7  # Should be roughly centered


class TestLossEstimation:
    """Test financial loss estimation"""
    
    def test_loss_estimation_low_risk(self):
        """Test loss estimation for low-risk scenario"""
        loss = estimate_loss(risk_score=0.1, total_amount=100000)
        
        # Loss = 100000 * 0.02 * (1 + 0.1*3) = 2600
        expected = 100000 * 0.02 * (1 + 0.1 * 3)
        assert loss == pytest.approx(expected, rel=0.01)
    
    def test_loss_estimation_high_risk(self):
        """Test loss estimation for high-risk scenario"""
        loss = estimate_loss(risk_score=0.9, total_amount=100000)
        
        # Loss = 100000 * 0.02 * (1 + 0.9*3) = 7400
        expected = 100000 * 0.02 * (1 + 0.9 * 3)
        assert loss == pytest.approx(expected, rel=0.01)
    
    def test_loss_non_negative(self):
        """Loss should never be negative"""
        loss = estimate_loss(risk_score=0.0, total_amount=0)
        assert loss >= 0


class TestRecommendations:
    """Test recommendation generation"""
    
    def test_high_risk_high_returns(self):
        """High risk with high return rate"""
        features = {'return_rate': 0.25, 'qty_volatility': 0.3}
        recommendation = get_recommendations(0.8, features)
        
        assert "return patterns" in recommendation.lower()
    
    def test_high_risk_high_volatility(self):
        """High risk with high volatility"""
        features = {'return_rate': 0.05, 'qty_volatility': 0.6}
        recommendation = get_recommendations(0.75, features)
        
        assert "cycle counts" in recommendation.lower()
    
    def test_medium_risk(self):
        """Medium risk recommendation"""
        features = {'return_rate': 0.1, 'qty_volatility': 0.3}
        recommendation = get_recommendations(0.5, features)
        
        assert "monitor" in recommendation.lower()
    
    def test_low_risk(self):
        """Low risk recommendation"""
        features = {'return_rate': 0.05, 'qty_volatility': 0.2}
        recommendation = get_recommendations(0.2, features)
        
        assert "low risk" in recommendation.lower()


class TestEndToEnd:
    """End-to-end integration tests"""
    
    def test_full_workflow(self):
        """Test complete upload -> predict -> retrieve workflow"""
        # 1. Upload data
        data = {
            'store_id': ['JHB-001'] * 20 + ['CPT-002'] * 20,
            'sku': [f'SKU-{i:03d}' for i in range(40)],
            'quantity': np.random.randint(1, 10, 40),
            'amount': np.random.uniform(100, 1000, 40),
            'transaction_type': ['sale'] * 35 + ['return'] * 5
        }
        df = pd.DataFrame(data)
        csv_buffer = io.StringIO()
        df.to_csv(csv_buffer, index=False)
        csv_buffer.seek(0)
        
        files = {'file': ('test.csv', csv_buffer, 'text/csv')}
        upload_response = client.post("/upload", files=files, auth=VALID_AUTH)
        
        assert upload_response.status_code == 200
        job_id = upload_response.json()["job_id"]
        
        # 2. Check status
        status_response = client.get(f"/status/{job_id}", auth=VALID_AUTH)
        assert status_response.status_code == 200
        
        # 3. Run prediction
        predict_response = client.post(
            f"/predict/{job_id}",
            auth=VALID_AUTH,
            json={"recipients": ["test@example.com"], "threshold": 0.8}
        )
        
        assert predict_response.status_code == 200
        result = predict_response.json()
        
        # Validate result structure
        assert "stores" in result
        assert "summary" in result
        assert len(result["stores"]) > 0
        
        # Validate store structure
        store = result["stores"][0]
        assert "store_id" in store
        assert "risk_score" in store
        assert "risk_level" in store
        assert "estimated_loss" in store
        assert "top_features" in store
        assert "skus" in store
        
        # 4. Retrieve results
        result_response = client.get(f"/result/{job_id}", auth=VALID_AUTH)
        assert result_response.status_code == 200


# Run tests with coverage
# pytest test_main.py -v --cov=main --cov-report=html

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--cov=main"])