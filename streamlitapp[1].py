import streamlit as st
import pandas as pd
import os
import plotly.express as px

# ---------------------- PAGE CONFIG ----------------------
st.set_page_config(page_title="🛍️ Product Analytics Dashboard", layout="wide")

# ---------------------- THEME TOGGLE ----------------------
theme = st.sidebar.radio("🎨 Theme", ["🌞 Light", "🌙 Dark"], index=0)
if theme == "🌙 Dark":
    bg_color, text_color, accent = "#121212", "#f0f0f0", "#AB63FA"
else:
    bg_color, text_color, accent = "#ffffff", "#000000", "#636EFA"

st.markdown(f"""
    <style>
        .stApp {{
            background-color: {bg_color};
            color: {text_color};
        }}
        .metric-card {{
            border-radius: 15px;
            padding: 1.2rem;
            background: linear-gradient(135deg, {accent}33, {accent}11);
            text-align: center;
            box-shadow: 0px 2px 6px rgba(0,0,0,0.1);
            transition: transform 0.2s ease;
        }}
        .metric-card:hover {{
            transform: scale(1.04);
        }}
        .metric-value {{
            font-size: 1.8rem;
            font-weight: bold;
        }}
        .metric-label {{
            font-size: 1rem;
            opacity: 0.8;
        }}
    </style>
""", unsafe_allow_html=True)

st.title("🛍️ Product Analytics Dashboard")

# ---------------------- SAFE CSV READER ----------------------
@st.cache_data
def safe_read_csv(path, name):
    try:
        df = pd.read_csv(path)
    except pd.errors.ParserError:
        st.warning(f"⚠️ Parsing error in `{name}` — skipping malformed rows.")
        df = pd.read_csv(path, on_bad_lines='skip', dtype=str)
    except Exception as e:
        st.error(f"⚠️ Could not load `{name}`: {e}")
        return pd.DataFrame()
    df.columns = df.columns.str.strip().str.lower()
    return df


@st.cache_data
def load_data(products_file_path, predictions_file_path):
    products_df = safe_read_csv(products_file_path, "products.csv")
    predictions_df = safe_read_csv(predictions_file_path, "predicted_prices.csv")

    if products_df.empty:
        return pd.DataFrame()

    if 'product_id' not in products_df.columns:
        st.error("❌ 'product_id' column missing in products.csv.")
        return pd.DataFrame()

    if 'product_id' not in predictions_df.columns and 'sample_id' in predictions_df.columns:
        predictions_df.rename(columns={'sample_id': 'product_id'}, inplace=True)

    products_df['product_id'] = products_df['product_id'].astype(str)
    if 'product_id' in predictions_df.columns:
        predictions_df['product_id'] = predictions_df['product_id'].astype(str)

    try:
        merged_df = pd.merge(products_df, predictions_df, on='product_id', how='left')
    except Exception:
        merged_df = pd.concat([products_df, predictions_df], axis=1)

    return merged_df


# ---------------------- FILE UPLOAD ----------------------
default_products = "products.csv"
default_predictions = "predicted_prices.csv"

if not os.path.exists(default_products):
    st.info("📤 Please upload your `products.csv` file:")
    uploaded_products = st.file_uploader("Upload products.csv", type="csv", key="products")
    if uploaded_products:
        with open("uploaded_products.csv", "wb") as f:
            f.write(uploaded_products.read())
        default_products = "uploaded_products.csv"
    else:
        st.stop()

if not os.path.exists(default_predictions):
    st.info("📤 Please upload your `predicted_prices.csv` file (optional):")
    uploaded_predictions = st.file_uploader("Upload predicted_prices.csv", type="csv", key="predictions")
    if uploaded_predictions:
        with open("uploaded_predictions.csv", "wb") as f:
            f.write(uploaded_predictions.read())
        default_predictions = "uploaded_predictions.csv"
    else:
        st.warning("No predictions file uploaded. Showing actual prices only.")
        default_predictions = None

# ---------------------- LOAD DATA ----------------------
df = load_data(default_products, default_predictions if default_predictions else default_products)
if df.empty:
    st.warning("⚠️ No valid data loaded.")
    st.stop()

# Convert to numeric/datetime where possible
for col in df.columns:
    df[col] = pd.to_numeric(df[col], errors='ignore')
date_cols = [c for c in df.columns if 'date' in c or 'time' in c]
for col in date_cols:
    df[col] = pd.to_datetime(df[col], errors='coerce')

# ---------------------- AUTO-DETECT PRICE COLUMN ----------------------
possible_price_cols = [c for c in df.columns if any(x in c for x in ["price", "cost", "value", "amount", "mrp"])]
price_col = possible_price_cols[0] if possible_price_cols else None
pred_col = "predicted_price" if "predicted_price" in df.columns else None

st.sidebar.markdown("### ⚙️ Detected Columns")
st.sidebar.write(f"**Price column:** {price_col if price_col else 'Not found'}")
st.sidebar.write(f"**Prediction column:** {pred_col if pred_col else 'Not found'}")

# ---------------------- KPI SUMMARY ----------------------
st.subheader("📊 Key Performance Indicators")
col1, col2, col3, col4 = st.columns(4)

total_products = len(df)
avg_price = df[price_col].mean() if price_col else None
max_pred = df[pred_col].max() if pred_col else None
corr = None
if price_col and pred_col:
    try:
        corr = df[[price_col, pred_col]].corr().iloc[0, 1]
    except Exception:
        corr = None

with col1:
    st.markdown(f"<div class='metric-card'><div class='metric-value'>{total_products:,}</div><div class='metric-label'>Total Products</div></div>", unsafe_allow_html=True)
with col2:
    if avg_price:
        st.markdown(f"<div class='metric-card'><div class='metric-value'>₹{avg_price:,.2f}</div><div class='metric-label'>Average {price_col.title()}</div></div>", unsafe_allow_html=True)
with col3:
    if max_pred:
        st.markdown(f"<div class='metric-card'><div class='metric-value'>₹{max_pred:,.2f}</div><div class='metric-label'>Highest Prediction</div></div>", unsafe_allow_html=True)
with col4:
    if corr:
        st.markdown(f"<div class='metric-card'><div class='metric-value'>{corr:.2f}</div><div class='metric-label'>Correlation ({price_col} ↔ {pred_col})</div></div>", unsafe_allow_html=True)

# ---------------------- DATA PREVIEW ----------------------
st.subheader("🧾 Data Preview")
st.dataframe(df.head(20), use_container_width=True)

# ---------------------- VISUALIZATIONS ----------------------
numeric_cols = df.select_dtypes(include=['float64', 'int64']).columns.tolist()
categorical_cols = df.select_dtypes(include=['object']).columns.tolist()

# --- HISTOGRAM ---
if price_col:
    st.subheader("📈 Price Distribution")
    fig = px.histogram(df, x=price_col, nbins=40, title=f"Distribution of {price_col}",
                       color_discrete_sequence=[accent])
    fig.update_layout(plot_bgcolor=bg_color, paper_bgcolor=bg_color, font_color=text_color)
    st.plotly_chart(fig, use_container_width=True)

# --- SCATTER ---
if price_col and pred_col:
    st.subheader("💡 Actual vs Predicted Scatter")
    fig = px.scatter(df, x=price_col, y=pred_col, title=f"{price_col} vs {pred_col}",
                     color_discrete_sequence=["#00CC96"])
    fig.update_layout(plot_bgcolor=bg_color, paper_bgcolor=bg_color, font_color=text_color)
    st.plotly_chart(fig, use_container_width=True)

# --- CATEGORY-WISE ---
if categorical_cols and price_col:
    st.subheader("🏷️ Average Price by Category")
    cat = st.selectbox("Select category column", categorical_cols, key="cat_avg")
    avg_df = df.groupby(cat)[price_col].mean().reset_index().sort_values(price_col, ascending=False)
    fig = px.bar(avg_df, x=cat, y=price_col, color=price_col, color_continuous_scale="Viridis",
                 title=f"Average {price_col} by {cat}")
    fig.update_layout(plot_bgcolor=bg_color, paper_bgcolor=bg_color, font_color=text_color, xaxis_tickangle=45)
    st.plotly_chart(fig, use_container_width=True)

# --- TIME TREND ---
if date_cols and price_col:
    st.subheader("⏳ Trend Over Time")
    time_col = st.selectbox("Select date/time column", date_cols)
    trend_df = df.groupby(time_col)[price_col].mean().reset_index().sort_values(time_col)
    fig = px.line(trend_df, x=time_col, y=price_col, title=f"{price_col} Trend Over Time",
                  color_discrete_sequence=["#EF553B"])
    fig.update_layout(plot_bgcolor=bg_color, paper_bgcolor=bg_color, font_color=text_color)
    st.plotly_chart(fig, use_container_width=True)

st.success("✅ Dashboard Ready — Works with any dataset!")
