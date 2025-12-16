"""
Synthetic Retail Data Generator for ShieldRetail
Generates realistic transaction, receipt, return, and stocktake data
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import argparse

class RetailDataGenerator:
    def __init__(
        self,
        num_stores=10,
        num_days=90,
        sku_per_store=200,
        baseline_shrink_rate=0.02,
        orc_events_frequency=0.05
    ):
        self.num_stores = num_stores
        self.num_days = num_days
        self.sku_per_store = sku_per_store
        self.baseline_shrink_rate = baseline_shrink_rate
        self.orc_events_frequency = orc_events_frequency
        
        # Store metadata
        self.store_ids = [f"JHB-{str(i+1).zfill(3)}" if i < 4 
                         else f"CPT-{str(i+1).zfill(3)}" if i < 7
                         else f"DBN-{str(i+1).zfill(3)}"
                         for i in range(num_stores)]
        
        # Product categories and SKUs
        self.categories = [
            'Electronics', 'Apparel', 'Groceries', 'Home & Garden',
            'Beauty', 'Sports', 'Toys', 'Books'
        ]
        
        self.skus = [f"SKU-{str(i).zfill(6)}" 
                    for i in range(1000, 1000 + sku_per_store)]
        
        # Price ranges by category
        self.price_ranges = {
            'Electronics': (500, 5000),
            'Apparel': (150, 1200),
            'Groceries': (10, 200),
            'Home & Garden': (100, 2000),
            'Beauty': (50, 500),
            'Sports': (200, 3000),
            'Toys': (80, 800),
            'Books': (100, 400)
        }
        
    def generate_store_metadata(self):
        """Generate store metadata"""
        stores = []
        
        for store_id in self.store_ids:
            city = store_id.split('-')[0]
            stores.append({
                'store_id': store_id,
                'city': city,
                'region': 'Gauteng' if city == 'JHB' else 
                         'Western Cape' if city == 'CPT' else 'KwaZulu-Natal',
                'store_type': random.choice(['Mall', 'Standalone', 'Strip Center']),
                'size_sqm': random.randint(500, 3000),
                'employees': random.randint(15, 80)
            })
        
        return pd.DataFrame(stores)
    
    def generate_product_catalog(self):
        """Generate product catalog"""
        products = []
        
        for sku in self.skus:
            category = random.choice(self.categories)
            price_range = self.price_ranges[category]
            
            products.append({
                'sku': sku,
                'category': category,
                'unit_price': round(random.uniform(*price_range), 2),
                'cost_price': round(random.uniform(price_range[0] * 0.5, 
                                                   price_range[1] * 0.6), 2),
                'high_theft_risk': category in ['Electronics', 'Beauty'],
                'weight_kg': round(random.uniform(0.1, 5.0), 2)
            })
        
        return pd.DataFrame(products)
    
    def generate_transactions(self, product_catalog):
        """Generate sales transactions with shrinkage patterns"""
        transactions = []
        start_date = datetime.now() - timedelta(days=self.num_days)
        
        # Identify high-risk stores (20% of stores have elevated shrinkage)
        high_risk_stores = random.sample(
            self.store_ids, 
            int(len(self.store_ids) * 0.2)
        )
        
        for day in range(self.num_days):
            date = start_date + timedelta(days=day)
            
            for store_id in self.store_ids:
                is_high_risk = store_id in high_risk_stores
                
                # More transactions on weekends
                is_weekend = date.weekday() >= 5
                txn_multiplier = 1.5 if is_weekend else 1.0
                
                # Number of transactions per day per store
                num_txns = int(random.randint(50, 150) * txn_multiplier)
                
                for _ in range(num_txns):
                    # Select random SKU
                    sku_data = product_catalog.sample(1).iloc[0]
                    
                    # Transaction time (store hours: 9 AM - 9 PM)
                    hour = random.randint(9, 21)
                    minute = random.randint(0, 59)
                    timestamp = date.replace(hour=hour, minute=minute)
                    
                    # Quantity (most transactions are 1-3 items)
                    quantity = np.random.choice([1, 2, 3, 4, 5], 
                                               p=[0.5, 0.25, 0.15, 0.07, 0.03])
                    
                    # Calculate amount
                    amount = quantity * sku_data['unit_price']
                    
                    # Transaction type
                    transaction_type = 'sale'
                    
                    transactions.append({
                        'transaction_id': f"TXN-{len(transactions)+1:08d}",
                        'store_id': store_id,
                        'sku': sku_data['sku'],
                        'timestamp': timestamp.isoformat(),
                        'quantity': quantity,
                        'amount': round(amount, 2),
                        'transaction_type': transaction_type,
                        'payment_method': random.choice(['card', 'cash', 'mobile']),
                        'employee_id': f"EMP-{random.randint(1000, 9999)}"
                    })
        
        return pd.DataFrame(transactions)
    
    def generate_returns(self, transactions_df, product_catalog):
        """Generate return transactions (elevated for high-risk stores/SKUs)"""
        returns = []
        
        # Sample 5-15% of transactions for returns
        return_sample = transactions_df.sample(frac=random.uniform(0.05, 0.15))
        
        for _, txn in return_sample.iterrows():
            # Return happens 1-30 days after purchase
            original_date = datetime.fromisoformat(txn['timestamp'])
            return_date = original_date + timedelta(days=random.randint(1, 30))
            
            # Partial or full return
            return_qty = random.randint(1, txn['quantity'])
            
            returns.append({
                'transaction_id': f"RET-{len(returns)+1:08d}",
                'original_transaction_id': txn['transaction_id'],
                'store_id': txn['store_id'],
                'sku': txn['sku'],
                'timestamp': return_date.isoformat(),
                'quantity': return_qty,
                'amount': round(return_qty * (txn['amount'] / txn['quantity']), 2),
                'transaction_type': 'return',
                'reason': random.choice(['defective', 'unwanted', 'wrong_item', 'no_receipt']),
                'employee_id': f"EMP-{random.randint(1000, 9999)}"
            })
        
        return pd.DataFrame(returns)
    
    def generate_receipts(self, product_catalog):
        """Generate stock receipt data"""
        receipts = []
        start_date = datetime.now() - timedelta(days=self.num_days)
        
        for store_id in self.store_ids:
            # Weekly deliveries
            for week in range(self.num_days // 7):
                delivery_date = start_date + timedelta(days=week * 7)
                
                # 30-50 SKUs per delivery
                num_items = random.randint(30, 50)
                selected_skus = random.sample(self.skus, num_items)
                
                for sku in selected_skus:
                    sku_data = product_catalog[product_catalog['sku'] == sku].iloc[0]
                    
                    # Quantity received
                    quantity = random.randint(20, 100)
                    
                    receipts.append({
                        'receipt_id': f"RCP-{len(receipts)+1:08d}",
                        'store_id': store_id,
                        'sku': sku,
                        'timestamp': delivery_date.isoformat(),
                        'quantity': quantity,
                        'cost_amount': round(quantity * sku_data['cost_price'], 2),
                        'supplier_id': f"SUP-{random.randint(100, 999)}",
                        'po_number': f"PO-{random.randint(10000, 99999)}"
                    })
        
        return pd.DataFrame(receipts)
    
    def generate_stocktakes(self, product_catalog):
        """Generate cycle count / stocktake data with shrinkage"""
        stocktakes = []
        start_date = datetime.now() - timedelta(days=self.num_days)
        
        # Monthly stocktakes
        for month in range(self.num_days // 30):
            count_date = start_date + timedelta(days=month * 30)
            
            for store_id in self.store_ids:
                # Count 40-60 SKUs per stocktake
                num_skus = random.randint(40, 60)
                selected_skus = random.sample(self.skus, num_skus)
                
                for sku in selected_skus:
                    sku_data = product_catalog[product_catalog['sku'] == sku].iloc[0]
                    
                    # Expected quantity (system qty)
                    expected_qty = random.randint(10, 200)
                    
                    # Actual quantity (with shrinkage)
                    shrink_rate = self.baseline_shrink_rate
                    
                    # Higher shrinkage for high-theft items
                    if sku_data['high_theft_risk']:
                        shrink_rate *= 1.5
                    
                    # Random variance
                    variance = np.random.normal(0, 0.02)
                    actual_qty = int(expected_qty * (1 - shrink_rate + variance))
                    actual_qty = max(0, actual_qty)
                    
                    variance_qty = expected_qty - actual_qty
                    variance_amount = variance_qty * sku_data['unit_price']
                    
                    stocktakes.append({
                        'stocktake_id': f"STK-{len(stocktakes)+1:08d}",
                        'store_id': store_id,
                        'sku': sku,
                        'timestamp': count_date.isoformat(),
                        'expected_qty': expected_qty,
                        'actual_qty': actual_qty,
                        'variance_qty': variance_qty,
                        'variance_amount': round(variance_amount, 2),
                        'counted_by': f"EMP-{random.randint(1000, 9999)}"
                    })
        
        return pd.DataFrame(stocktakes)
    
    def inject_orc_events(self, transactions_df):
        """Inject Organized Retail Crime (ORC) events"""
        orc_events = []
        
        # Select random stores for ORC
        num_orc_events = int(len(transactions_df) * self.orc_events_frequency)
        orc_sample = transactions_df.sample(num_orc_events)
        
        for _, txn in orc_sample.iterrows():
            # ORC characteristics: high quantity, electronics/beauty, cash
            orc_events.append({
                'transaction_id': txn['transaction_id'],
                'store_id': txn['store_id'],
                'sku': txn['sku'],
                'timestamp': txn['timestamp'],
                'quantity': random.randint(10, 50),  # Bulk theft
                'amount': txn['amount'] * random.randint(5, 15),
                'transaction_type': 'suspected_orc',
                'payment_method': 'cash',
                'employee_id': txn['employee_id'],
                'flag_reason': 'high_quantity_single_category'
            })
        
        return pd.DataFrame(orc_events)
    
    def generate_all(self, output_dir='data'):
        """Generate all datasets"""
        import os
        os.makedirs(output_dir, exist_ok=True)
        
        print("Generating store metadata...")
        stores = self.generate_store_metadata()
        stores.to_csv(f'{output_dir}/store_metadata.csv', index=False)
        
        print("Generating product catalog...")
        products = self.generate_product_catalog()
        products.to_csv(f'{output_dir}/product_catalog.csv', index=False)
        
        print("Generating transactions...")
        transactions = self.generate_transactions(products)
        
        print("Generating returns...")
        returns = self.generate_returns(transactions, products)
        
        print("Injecting ORC events...")
        orc_events = self.inject_orc_events(transactions)
        
        # Combine all transaction types
        all_transactions = pd.concat([
            transactions,
            returns,
            orc_events
        ], ignore_index=True)
        
        all_transactions.to_csv(f'{output_dir}/transactions.csv', index=False)
        
        print("Generating receipts...")
        receipts = self.generate_receipts(products)
        receipts.to_csv(f'{output_dir}/receipts.csv', index=False)
        
        print("Generating stocktakes...")
        stocktakes = self.generate_stocktakes(products)
        stocktakes.to_csv(f'{output_dir}/stocktake.csv', index=False)
        
        print(f"\nData generation complete!")
        print(f"Output directory: {output_dir}")
        print(f"- Stores: {len(stores)}")
        print(f"- Products: {len(products)}")
        print(f"- Transactions: {len(all_transactions)}")
        print(f"- Receipts: {len(receipts)}")
        print(f"- Stocktakes: {len(stocktakes)}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Generate synthetic retail data')
    parser.add_argument('--stores', type=int, default=10, help='Number of stores')
    parser.add_argument('--days', type=int, default=90, help='Number of days')
    parser.add_argument('--skus', type=int, default=200, help='SKUs per store')
    parser.add_argument('--shrink-rate', type=float, default=0.02, 
                       help='Baseline shrinkage rate')
    parser.add_argument('--orc-freq', type=float, default=0.05,
                       help='ORC event frequency')
    parser.add_argument('--output', type=str, default='data',
                       help='Output directory')
    
    args = parser.parse_args()
    
    generator = RetailDataGenerator(
        num_stores=args.stores,
        num_days=args.days,
        sku_per_store=args.skus,
        baseline_shrink_rate=args.shrink_rate,
        orc_events_frequency=args.orc_freq
    )
    
    generator.generate_all(args.output)