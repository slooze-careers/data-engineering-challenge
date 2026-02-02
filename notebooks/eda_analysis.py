
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import re
import os

# Set style
sns.set(style="whitegrid")

DATA_FILE = "data/indiamart_machines.csv"
PLOTS_DIR = "notebooks/plots"

if not os.path.exists(PLOTS_DIR):
    os.makedirs(PLOTS_DIR)

def clean_price(price_str):
    if pd.isna(price_str):
        return None
    # Remove currency symbol, commas, and whitespace
    clean = re.sub(r'[^\d.]', '', str(price_str))
    try:
        val = float(clean)
        if val < 100: # Suspiciously low for valid machinery price, possibly "Ask Price" or placeholder
             return None 
        return val
    except ValueError:
        return None

def main():
    print("Loading data...")
    try:
        df = pd.read_csv(DATA_FILE)
    except FileNotFoundError:
        print(f"File not found: {DATA_FILE}")
        return

    print(f"Initial shape: {df.shape}")
    
    # Data Cleaning
    print("Cleaning data...")
    df['Cleaned_Price'] = df['Price'].apply(clean_price)
    
    # Convert Rating to numeric
    df['Rating'] = pd.to_numeric(df['Rating'], errors='coerce')
    
    # Save cleaned data
    cleaned_file = "data/indiamart_machines_cleaned.csv"
    df.to_csv(cleaned_file, index=False)
    print(f"Cleaned data saved to {cleaned_file}")
    
    # Analysis
    print("\n--- Summary Statistics ---")
    print(df.describe())
    
    print("\n--- Missing Values ---")
    print(df.isnull().sum())
    
    # 1. Products per Category
    plt.figure(figsize=(10, 6))
    sns.countplot(y='Category', data=df, order=df['Category'].value_counts().index)
    plt.title('Number of Products per Category')
    plt.tight_layout()
    plt.savefig(f"{PLOTS_DIR}/products_per_category.png")
    print("Saved products_per_category.png")
    
    # 2. Price Distribution by Category (Boxplot)
    plt.figure(figsize=(12, 8))
    # Filter out extreme outliers for better visualization
    q95 = df['Cleaned_Price'].quantile(0.95)
    filtered_df = df[df['Cleaned_Price'] < q95]
    
    sns.boxplot(x='Cleaned_Price', y='Category', data=filtered_df)
    plt.title('Price Distribution by Category (Excluding Top 5% Outliers)')
    plt.xlabel('Price (INR)')
    plt.tight_layout()
    plt.savefig(f"{PLOTS_DIR}/price_distribution.png")
    print("Saved price_distribution.png")
    
    # 3. Top Cities
    plt.figure(figsize=(10, 8))
    top_cities = df['City'].value_counts().head(15)
    sns.barplot(x=top_cities.values, y=top_cities.index)
    plt.title('Top 15 Cities for Suppliers')
    plt.xlabel('Number of Suppliers')
    plt.tight_layout()
    plt.savefig(f"{PLOTS_DIR}/top_cities.png")
    print("Saved top_cities.png")
    
    # 4. Rating Distribution
    plt.figure(figsize=(8, 6))
    sns.histplot(df['Rating'].dropna(), bins=20, kde=True)
    plt.title('Distribution of Supplier Ratings')
    plt.xlabel('Rating')
    plt.tight_layout()
    plt.savefig(f"{PLOTS_DIR}/rating_distribution.png")
    print("Saved rating_distribution.png")

    print("\nAnalysis Complete!")

if __name__ == "__main__":
    main()
