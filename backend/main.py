"""
ShieldRetail Enhanced Backend - FIXED VERSION
Handles CORS properly and works with React frontend
"""

from fastapi import FastAPI, File, UploadFile, HTTPException, Depends, status, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel
from typing import List, Dict, Optional
import pandas as pd
import numpy as np
from datetime import datetime
import logging
import uuid
import io
import secrets

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="ShieldRetail API",
    description="AI-Powered Retail Shrinkage Intelligence",
    version="2.0.0"
)

# CORS Configuration - IMPORTANT!
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],  # React dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"]
)

# Security
security = HTTPBasic()

# Storage
jobs_db = {}
predictions_db = {}
historical_predictions = {}

# Auth
AUTHORIZED_USERS = {
    "manager@shieldretail.co.za": "Manager123!",
    "regional@shieldretail.co.za": "Regional123!",
    "admin@shieldretail.co.za": "Admin123!"
}

# Models
class UploadResponse(BaseModel):
    job_id: str
    status: str
    message: str
    data_summary: Dict

class SKURisk(BaseModel):
    sku: str
    risk_score: float
    estimated_loss: float
    recommended_action: str

class StoreRisk(BaseModel):
    store_id: str
    risk_score: float
    risk_level: str
    estimated_loss: float
    top_features: List[str]
    skus: List[SKURisk]

class PredictionResult(BaseModel):
    job_id: str
    timestamp: str
    stores: List[StoreRisk]
    summary: Dict

# Authentication
def verify_credentials(credentials: HTTPBasicCredentials = Depends(security)):
    correct_username = credentials.username in AUTHORIZED_USERS
    correct_password = False
    
    if correct_username:
        correct_password = secrets.compare_digest(
            credentials.password,
            AUTHORIZED_USERS[credentials.username]
        )
    
    if not (correct_username and correct_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
    
    return credentials.username

# Feature Engineering
def calculate_features(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate ML features from transaction data"""
    logger.info(f"🤖 AI: Processing {len(df)} transactions...")
    
    # Ensure transaction_type exists
    if 'transaction_type' not in df.columns:
        df['transaction_type'] = 'sale'
    
    # Aggregate by store and SKU
    features = df.groupby(['store_id', 'sku']).agg({
        'quantity': ['sum', 'std', 'count'],
        'amount': ['sum', 'mean'],
        'transaction_type': lambda x: (x == 'return').sum(),
    }).reset_index()
    
    features.columns = ['store_id', 'sku', 'total_qty', 'qty_std', 'txn_count', 
                        'total_amount', 'avg_amount', 'return_count']
    
    # Calculate derived features
    features['return_rate'] = features['return_count'] / features['txn_count']
    features['avg_qty_per_txn'] = features['total_qty'] / features['txn_count']
    features['qty_volatility'] = features['qty_std'] / (features['total_qty'] + 1)
    
    # Handle missing values
    features = features.fillna(0)
    
    logger.info(f"   ✓ Created {len(features)} store-SKU features")
    
    return features

# ML Model Training
def train_anomaly_model(features: pd.DataFrame) -> tuple:
    """Train IsolationForest model"""
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    
    logger.info("🤖 AI: Training IsolationForest model...")
    
    feature_cols = ['total_qty', 'qty_std', 'txn_count', 'total_amount', 
                    'return_rate', 'avg_qty_per_txn', 'qty_volatility']
    
    X = features[feature_cols].values
    
    # Standardize
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    # Train IsolationForest
    model = IsolationForest(
        contamination=0.1,
        random_state=42,
        n_estimators=100
    )
    model.fit(X_scaled)
    
    # Get risk scores
    scores = model.score_samples(X_scaled)
    risk_scores = 1 - (scores - scores.min()) / (scores.max() - scores.min())
    
    features['risk_score'] = risk_scores
    
    high_risk = (risk_scores > 0.7).sum()
    logger.info(f"   ✓ Model trained! Found {high_risk} high-risk items")
    
    return model, scaler, features, feature_cols

# Loss Estimation
def estimate_loss(risk_score: float, total_amount: float) -> float:
    """Estimate financial loss"""
    baseline_shrink_rate = 0.02
    risk_multiplier = 1 + (risk_score * 3)
    estimated_loss = total_amount * baseline_shrink_rate * risk_multiplier
    return max(0, estimated_loss)

# Recommendations
def get_recommendations(risk_score: float, features: Dict) -> str:
    """Generate recommendations"""
    if risk_score > 0.7:
        if features.get('return_rate', 0) > 0.2:
            return "URGENT: Review return patterns and employee training"
        elif features.get('qty_volatility', 0) > 0.5:
            return "URGENT: Increase cycle counts and inventory audits"
        else:
            return "URGENT: Investigate POS anomalies"
    elif risk_score > 0.4:
        return "MONITOR: Schedule routine verification"
    else:
        return "LOW RISK: Continue standard monitoring"

# API Endpoints
@app.get("/")
async def root():
    return {
        "service": "ShieldRetail API",
        "version": "2.0.0",
        "status": "operational"
    }

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "active_jobs": len(jobs_db),
        "completed_predictions": len(predictions_db)
    }

@app.post("/upload", response_model=UploadResponse)
async def upload_data(
    file: UploadFile = File(...),
    username: str = Depends(verify_credentials)
):
    """Upload CSV transaction data"""
    try:
        job_id = str(uuid.uuid4())
        
        logger.info("="*60)
        logger.info(f"📁 NEW UPLOAD: {file.filename}")
        logger.info(f"   User: {username}")
        logger.info(f"   Job ID: {job_id}")
        
        # Read CSV
        contents = await file.read()
        df = pd.read_csv(io.StringIO(contents.decode('utf-8')))
        
        logger.info(f"📊 DATA LOADED:")
        logger.info(f"   Rows: {len(df)}")
        logger.info(f"   Columns: {list(df.columns)}")
        
        # Validate required columns
        required_cols = ['store_id', 'sku', 'quantity', 'amount']
        missing_cols = [col for col in required_cols if col not in df.columns]
        
        if missing_cols:
            raise HTTPException(
                status_code=400,
                detail=f"Missing required columns: {missing_cols}. Required: {required_cols}"
            )
        
        # Get statistics
        unique_stores = df['store_id'].nunique()
        unique_skus = df['sku'].nunique()
        total_amount = df['amount'].sum()
        
        logger.info(f"📈 STATISTICS:")
        logger.info(f"   Stores: {unique_stores}")
        logger.info(f"   SKUs: {unique_skus}")
        logger.info(f"   Total Value: R{total_amount:,.2f}")
        
        # Store job
        jobs_db[job_id] = {
            "status": "ready",
            "progress": 0.0,
            "data": df,
            "user": username,
            "timestamp": datetime.now().isoformat(),
            "filename": file.filename
        }
        
        data_summary = {
            "rows": len(df),
            "stores": unique_stores,
            "skus": unique_skus,
            "total_value": f"R{total_amount:,.2f}"
        }
        
        logger.info(f"✅ UPLOAD COMPLETE - Ready for prediction")
        logger.info("="*60)
        
        return UploadResponse(
            job_id=job_id,
            status="ready",
            message=f"Successfully uploaded {len(df)} transactions",
            data_summary=data_summary
        )
        
    except Exception as e:
        logger.error(f"❌ Upload error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/predict/{job_id}")
async def predict(
    job_id: str,
    request: Request,
    username: str = Depends(verify_credentials)
):
    """Run AI prediction"""
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Job not found")
    
    try:
        # Get email config from request body
        body = await request.json()
        email_recipients = body.get('recipients', [])
        threshold = body.get('threshold', 0.8)
        
        job = jobs_db[job_id]
        df = job["data"]
        
        logger.info("="*60)
        logger.info("🤖 STARTING AI PREDICTION")
        logger.info(f"   Job ID: {job_id}")
        logger.info(f"   Data: {len(df)} rows")
        
        job["progress"] = 0.2
        
        # Feature Engineering
        logger.info("\n🔬 PHASE 1: Feature Engineering")
        features = calculate_features(df)
        job["progress"] = 0.5
        
        # Train Model
        logger.info("\n🧠 PHASE 2: Training ML Model")
        model, scaler, features_with_scores, feature_cols = train_anomaly_model(features)
        job["progress"] = 0.8
        
        # Generate Predictions
        logger.info("\n📊 PHASE 3: Generating Predictions")
        stores_list = []
        
        for store_id in features_with_scores['store_id'].unique():
            store_data = features_with_scores[
                features_with_scores['store_id'] == store_id
            ].copy()
            
            store_risk_score = store_data['risk_score'].mean()
            total_amount = store_data['total_amount'].sum()
            
            # Risk level
            if store_risk_score > 0.7:
                risk_level = "High"
            elif store_risk_score > 0.4:
                risk_level = "Medium"
            else:
                risk_level = "Low"
            
            # Top SKUs
            top_skus = store_data.nlargest(5, 'risk_score')
            sku_risks = []
            
            for _, sku_row in top_skus.iterrows():
                sku_risks.append(SKURisk(
                    sku=sku_row['sku'],
                    risk_score=float(sku_row['risk_score']),
                    estimated_loss=estimate_loss(
                        sku_row['risk_score'],
                        sku_row['total_amount']
                    ),
                    recommended_action=get_recommendations(
                        sku_row['risk_score'],
                        sku_row.to_dict()
                    )
                ))
            
            # Top features
            top_features = []
            if store_data['return_rate'].mean() > 0.15:
                top_features.append(f"High return rate: {store_data['return_rate'].mean():.1%}")
            if store_data['qty_volatility'].mean() > 0.4:
                top_features.append("High transaction volatility")
            if len(top_features) == 0:
                top_features = ["Standard patterns"]
            
            store_risk = StoreRisk(
                store_id=store_id,
                risk_score=float(store_risk_score),
                risk_level=risk_level,
                estimated_loss=estimate_loss(store_risk_score, total_amount),
                top_features=top_features,
                skus=sku_risks
            )
            
            stores_list.append(store_risk)
            
            # Email alert
            if email_recipients and store_risk_score >= threshold:
                logger.info(f"📧 Alert: {store_id} exceeds threshold ({store_risk_score:.2f})")
        
        stores_list.sort(key=lambda x: x.risk_score, reverse=True)
        
        summary = {
            "total_stores": len(stores_list),
            "high_risk": sum(1 for s in stores_list if s.risk_level == "High"),
            "medium_risk": sum(1 for s in stores_list if s.risk_level == "Medium"),
            "low_risk": sum(1 for s in stores_list if s.risk_level == "Low"),
            "total_estimated_loss": sum(s.estimated_loss for s in stores_list)
        }
        
        result = PredictionResult(
            job_id=job_id,
            timestamp=datetime.now().isoformat(),
            stores=stores_list,
            summary=summary
        )
        
        predictions_db[job_id] = result
        
        if job_id not in historical_predictions:
            historical_predictions[job_id] = []
        historical_predictions[job_id].append(result)
        
        job["status"] = "completed"
        job["progress"] = 1.0
        
        logger.info("\n✅ PREDICTION COMPLETE")
        logger.info(f"   High Risk: {summary['high_risk']} stores")
        logger.info(f"   Est. Loss: R{summary['total_estimated_loss']:,.2f}")
        logger.info("="*60)
        
        return result
        
    except Exception as e:
        logger.error(f"❌ Prediction error: {str(e)}")
        job["status"] = "failed"
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/result/{job_id}", response_model=PredictionResult)
async def get_result(job_id: str, username: str = Depends(verify_credentials)):
    """Get prediction results"""
    if job_id not in predictions_db:
        raise HTTPException(status_code=404, detail="Results not found")
    return predictions_db[job_id]

@app.get("/status/{job_id}")
async def get_status(job_id: str, username: str = Depends(verify_credentials)):
    """Get job status"""
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs_db[job_id]
    return {
        "job_id": job_id,
        "status": job["status"],
        "progress": job["progress"]
    }

@app.get("/historical/{job_id}")
async def get_historical(job_id: str, username: str = Depends(verify_credentials)):
    """Get historical predictions"""
    if job_id not in historical_predictions:
        return []
    return historical_predictions[job_id]

if __name__ == "__main__":
    import uvicorn
    logger.info("🚀 Starting ShieldRetail API...")
    logger.info("   Frontend: http://localhost:3000")
    logger.info("   API Docs: http://localhost:8000/docs")
    uvicorn.run(app, host="0.0.0.0", port=8000)