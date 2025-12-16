import React, { useState, useEffect } from 'react';
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { AlertCircle, TrendingUp, Package, Store, Upload, LogOut, Eye, EyeOff } from 'lucide-react';
import './App.css';

const API_URL = "http://localhost:8000";

// Authentication Component
const LoginPage = ({ onLogin }) => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');

  const handleLogin = (e) => {
    e.preventDefault();
    const validUsers = {
      'manager@shieldretail.co.za': { password: 'Manager123!', role: 'Store Manager' },
      'regional@shieldretail.co.za': { password: 'Regional123!', role: 'Regional Manager' },
      'admin@shieldretail.co.za': { password: 'Admin123!', role: 'System Admin' }
    };

    if (validUsers[email] && validUsers[email].password === password) {
      onLogin({
        email,
        password, // REQUIRED for HTTP Basic
        role: validUsers[email].role
      });
      setError('');
    } else {
      setError('Invalid credentials.');
    }
  };

   return (
    <div className="login-container">
      <div className="login-card">
        <div className="login-header">
          <div className="logo-circle">
            <Package className="logo-icon" />
          </div>
          <h1 className="login-title">ShieldRetail</h1>
          <p className="login-subtitle">Shrinkage Intelligence Platform</p>
        </div>

        <div className="login-form">
          <div className="form-group">
            <label className="form-label">Email Address</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="form-input"
              placeholder="manager@shieldretail.co.za"
            />
          </div>

          <div className="form-group">
            <label className="form-label">Password</label>
            <div className="password-input-wrapper">
              <input
                type={showPassword ? 'text' : 'password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="form-input"
                placeholder="Enter your password"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="password-toggle"
              >
                {showPassword ? <EyeOff size={20} /> : <Eye size={20} />}
              </button>
            </div>
          </div>

          {error && (
            <div className="error-message">
              {error}
            </div>
          )}

          <button
            onClick={handleLogin}
            className="btn-primary btn-full"
          >
            Sign In
          </button>
        </div>

        <div className="demo-credentials">
          <p className="demo-title">Demo Credentials:</p>
          <p className="demo-text">manager@shieldretail.co.za / Manager123!</p>
          <p className="demo-text">regional@shieldretail.co.za / Regional123!</p>
        </div>
      </div>
    </div>
  );
};

// Main Dashboard Component
const ShieldRetailApp = () => {
  const [user, setUser] = useState(null);
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [results, setResults] = useState(null);
  const [selectedStore, setSelectedStore] = useState(null);
  const [historicalData, setHistoricalData] = useState({});
  const [error, setError] = useState(null);
  const [emailConfig, setEmailConfig] = useState({
    enabled: true,
    threshold: 0.8,
    recipients: 'security@shieldretail.co.za'
  });

const uploadData = async () => {
  if (!file) {
    setError('Please select a CSV file to upload.');
   return;
  }
  setUploading(true);
  setError('');

  try {
    // Prepare CSV file to send
    const formData = new FormData();
    formData.append('file', file);

    const auth = btoa(`${user.email}:${user.password}`);

    // Upload the CSV to FastAPI
    const uploadResp = await fetch(`${API_URL}/upload`, {
      method: 'POST',
      body: formData,
      headers: {
        'Authorization': 'Basic ' + auth // HTTP Basic auth
      }
    });

    if (!uploadResp.ok) {
      throw new Error(`Upload failed: ${uploadResp.statusText}`);
    }

    const uploadData = await uploadResp.json();
    const job_id = uploadData.job_id;

    console.log('Upload successful, job_id:', job_id);

    // Wait a moment for processing
    await new Promise(resolve => setTimeout(resolve, 1000));

    // Step 3: Trigger AI prediction
    const predictResp = await fetch(`${API_URL}/predict/${job_id}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Basic ' + btoa(`${user.email}:${user.password}`)
      },
      body: JSON.stringify({
        recipients: [emailConfig.recipients],
        threshold: emailConfig.threshold
      })
    });

    if (!predictResp.ok) {
      throw new Error(`Prediction failed: ${predictResp.statusText}`);
    }

    const predictionData = await predictResp.json();

    // Step 4: Update frontend state with real results
    setResults(predictionData);

    const timestamp = new Date().toISOString();
    const newHistory = { ...historicalData };
    predictionData.stores.forEach(store => {
      if (!newHistory[store.store_id]) newHistory[store.store_id] = [];
      newHistory[store.store_id].push({
        timestamp,
        risk_score: store.risk_score,
        estimated_loss: store.estimated_loss
      });
    });
    setHistoricalData(newHistory);

    // Trigger email alerts locally for high-risk stores
    const highRiskStores = predictionData.stores.filter(s => s.risk_score >= emailConfig.threshold);
    if (highRiskStores.length > 0 && emailConfig.enabled) {
      sendEmailAlerts(highRiskStores);
    }

  } catch (err) {
    console.error(err);
    alert(`Error: ${err.message}`);
  } finally {
    setUploading(false);
  }
};

  const sendEmailAlerts = (stores) => {
    stores.forEach(store => {
      console.log(`Email Alert Sent to ${emailConfig.recipients}`);
      console.log(`Store: ${store.store_id} | Risk Score: ${store.risk_score.toFixed(2)}`);
      console.log(`Top Factors: ${store.top_features.join(', ')}`);
    });
  };

  // done with mocking, now use real API
  const generateMockResults = () => {
    const stores = [];
    const storeIds = ['JHB-001', 'CPT-002', 'DBN-003', 'PTA-004', 'PE-005', 'BFN-006'];
    
    storeIds.forEach(id => {
      const riskScore = Math.random() * 0.4 + (Math.random() > 0.7 ? 0.5 : 0);
      const skus = [];
      
      for (let i = 0; i < 5; i++) {
        skus.push({
          sku: `SKU-${Math.floor(Math.random() * 9000 + 1000)}`,
          risk_score: Math.random() * 0.9,
          estimated_loss: Math.floor(Math.random() * 15000 + 1000),
          recommended_action: ['Increase cycle counts', 'Review POS data', 'Audit stock receipts', 'Check return patterns'][Math.floor(Math.random() * 4)]
        });
      }
      
      stores.push({
        store_id: id,
        risk_score: riskScore,
        risk_level: riskScore > 0.7 ? 'High' : riskScore > 0.4 ? 'Medium' : 'Low',
        estimated_loss: Math.floor(riskScore * 50000 + 5000),
        top_features: ['High return rate', 'POS anomalies', 'Stock variance'],
        skus: skus.sort((a, b) => b.risk_score - a.risk_score)
      });
    });
    
    return {
      stores: stores.sort((a, b) => b.risk_score - a.risk_score),
      summary: {
        total_stores: stores.length,
        high_risk: stores.filter(s => s.risk_score > 0.7).length,
        total_estimated_loss: stores.reduce((sum, s) => sum + s.estimated_loss, 0)
      }
    };
  };

  if (!user) {
    return <LoginPage onLogin={setUser} />;
  }

  return (
    <div className="app-container">
      {/* Header */}
      <div className="header">
        <div className="header-content">
          <div className="header-left">
            <Package size={32} className="header-icon" />
            <div>
              <h1 className="header-title">ShieldRetail</h1>
              <p className="header-subtitle">Shrinkage Intelligence Platform</p>
            </div>
          </div>
          <div className="header-right">
            <div className="user-info">
              <p className="user-role">{user.role}</p>
              <p className="user-email">{user.email}</p>
            </div>
            <button
              onClick={() => setUser(null)}
              className="btn-logout"
            >
              <LogOut size={16} />
              <span>Logout</span>
            </button>
          </div>
        </div>
      </div>

      <div className="main-content">
        {/* Upload Section */}
        <div className="card upload-card">
          <h2 className="card-title">Data Upload</h2>
          <div className="upload-controls">
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setFile(e.target.files[0])}
              className="file-input"
            />
            <button
              onClick={uploadData}
              disabled={!file || uploading}
              className="btn-primary"
            >
              <Upload size={20} />
              <span>{uploading ? 'Processing...' : 'Analyze'}</span>
            </button>
          </div>

          {error && (
            <div className="error-message" style={{ marginTop: '1rem' }}>
              {error}
            </div>
          )}

          {/* Email alert config */}
          <div className="email-config">
            <div className="email-config-header">
              <span className="config-label">Email Alerts</span>
              <label className="checkbox-label">
                <input
                  type="checkbox"
                  checked={emailConfig.enabled}
                  onChange={(e) => setEmailConfig({...emailConfig, enabled: e.target.checked})}
                  className="checkbox-input"
                />
                <span>Enabled</span>
              </label>
            </div>
            <div className="email-config-fields">
              <div className="config-field">
                <label className="config-field-label">Threshold:</label>
                <input
                  type="number"
                  value={emailConfig.threshold}
                  onChange={(e) => setEmailConfig({...emailConfig, threshold: parseFloat(e.target.value)})}
                  step="0.1"
                  min="0"
                  max="1"
                  className="config-input"
                />
              </div>
              <div className="config-field">
                <label className="config-field-label">Recipients:</label>
                <input
                  type="text"
                  value={emailConfig.recipients}
                  onChange={(e) => setEmailConfig({...emailConfig, recipients: e.target.value})}
                  className="config-input"
                />
              </div>
            </div>
          </div>
        </div>

        {results && (
          <>
            {/* summary cards */}
            <div className="summary-grid">
              <div className="summary-card">
                <div className="summary-card-content">
                  <div>
                    <p className="summary-label">Total Stores</p>
                    <p className="summary-value">{results.summary.total_stores}</p>
                  </div>
                  <Store className="summary-icon" />
                </div>
              </div>

              <div className="summary-card alert">
                <div className="summary-card-content">
                  <div>
                    <p className="summary-label">High Risk Stores</p>
                    <p className="summary-value alert-value">{results.summary.high_risk}</p>
                  </div>
                  <AlertCircle className="summary-icon alert-icon" />
                </div>
              </div>

              <div className="summary-card">
                <div className="summary-card-content">
                  <div>
                    <p className="summary-label">Est. Total Loss</p>
                    <p className="summary-value">
                      R{(results.summary.total_estimated_loss / 1000).toFixed(0)}k
                    </p>
                  </div>
                  <TrendingUp className="summary-icon warning-icon" />
                </div>
              </div>
            </div>

            {/* Store Risk Ranking & Details */}
            <div className="content-grid">
              <div className="card">
                <h3 className="card-title">Store Risk Ranking</h3>
                <div className="store-list">
                  {results.stores.map(store => (
                    <div
                      key={store.store_id}
                      onClick={() => setSelectedStore(store)}
                      className={`store-item ${selectedStore?.store_id === store.store_id ? 'selected' : ''}`}
                    >
                      <div className="store-header">
                        <span className="store-id">{store.store_id}</span>
                        <span className={`risk-badge risk-${store.risk_level.toLowerCase()}`}>
                          {store.risk_level}
                        </span>
                      </div>
                      <div className="store-stats">
                        <span>Risk: {(store.risk_score * 100).toFixed(0)}%</span>
                        <span>Loss: R{(store.estimated_loss / 1000).toFixed(1)}k</span>
                      </div>
                      <div className="progress-bar">
                        <div
                          className={`progress-fill progress-${store.risk_level.toLowerCase()}`}
                          style={{ width: `${store.risk_score * 100}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Store Detail */}
              <div className="card">
                {selectedStore ? (
                  <>
                    <h3 className="card-title">
                      {selectedStore.store_id} - Detailed Analysis
                    </h3>

                    {/* Historical Trend */}
                    {historicalData[selectedStore.store_id] && historicalData[selectedStore.store_id].length > 1 && (
                      <div className="chart-section">
                        <h4 className="chart-title">Risk Score Trend</h4>
                        <ResponsiveContainer width="100%" height={150}>
                          <LineChart data={historicalData[selectedStore.store_id]}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                            <XAxis dataKey="timestamp" hide />
                            <YAxis domain={[0, 1]} />
                            <Tooltip 
                              formatter={(value) => (value * 100).toFixed(0) + '%'}
                              labelFormatter={(label) => new Date(label).toLocaleDateString()}
                            />
                            <Line type="monotone" dataKey="risk_score" stroke="#4f46e5" strokeWidth={2} />
                          </LineChart>
                        </ResponsiveContainer>
                      </div>
                    )}

                    {/* Top Risk Factors */}
                    <div className="factors-section">
                      <h4 className="section-title">Top Risk Factors</h4>
                      <div className="factors-list">
                        {selectedStore.top_features.map((feature, idx) => (
                          <div key={idx} className="factor-item">
                            <div className="factor-dot" />
                            <span className="factor-text">{feature}</span>
                          </div>
                        ))}
                      </div>
                    </div>

                    {/* Top Risk SKUs */}
                    <h4 className="section-title">High-Risk SKUs</h4>
                    <div className="sku-list">
                      {selectedStore.skus.slice(0, 5).map(sku => (
                        <div key={sku.sku} className="sku-item">
                          <div className="sku-header">
                            <span className="sku-code">{sku.sku}</span>
                            <span className="sku-risk">
                              {(sku.risk_score * 100).toFixed(0)}%
                            </span>
                          </div>
                          <div className="sku-loss">
                            Est. Loss: R{(sku.estimated_loss / 1000).toFixed(1)}k
                          </div>
                          <div className="sku-action">
                            → {sku.recommended_action}
                          </div>
                        </div>
                      ))}
                    </div>
                  </>
                ) : (
                  <div className="empty-state">
                    <Store size={48} className="empty-icon" />
                    <p>Select a store to view details</p>
                  </div>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
};

export default ShieldRetailApp;