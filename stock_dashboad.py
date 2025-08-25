import yfinance as yf
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import pytz
import ta

# Fetch stock data based on ticker, period, & interval through Yahoo Finance API
def fetch_stock_data(ticker, period, interval):
    try:
        end_date = datetime.now()
        if period == '1wk':
            start_date = end_date - timedelta(days=7)
        else:
            start_date = end_date - timedelta(days=period)
        data = yf.download(ticker, start=start_date, end=end_date, interval=interval)
        if data.empty:
            st.error(f"No data found for {ticker}. Please check the ticker symbol and try again.")
            return None
        return data
    except Exception as e:
        st.error(f"Error fetching data: {e}")
        return None
    
# Format the date & time to ensure it is timezone aware with correct formatting
def process_data(data):
    if data.index.tzinfo is None:
        data.index = data.index.tz_localize('UTC')
    data.index = data.index.tz_convert('Europe/Berlin')
    data.reset_index(inplace=True)
    data.columns = data.columns.get_level_values(0)
    data.rename(columns={'Date': 'Datetime'}, inplace=True)
    return data    

# Calculate basic metrics from stock data
def calculate_metrics(data):
    data_close = data['Close'].squeeze()
    last_close = data_close.iloc[-1]
    prev_close = data_close.iloc[0]
    change = last_close - prev_close
    pct_change = (change / prev_close) * 100
    high = data['High'].squeeze().max()
    low = data['Low'].squeeze().min()
    volume = data['Volume'].squeeze().sum()
    return last_close, change, pct_change, high, low, volume

# Add technical indicators (SMA, EMA, RSI)
def add_technical_indicators(data):
    close = data['Close'].squeeze()
    volume = data['Volume'].squeeze()
    
    # --- Moving Averages ---
    data['SMA_20'] = ta.trend.sma_indicator(close, window=20)
    data['SMA_50'] = ta.trend.sma_indicator(close, window=50)
    data['EMA_20'] = ta.trend.ema_indicator(close, window=20)
    data['EMA_50'] = ta.trend.ema_indicator(close, window=50)
    # --- Momentum ---
    data['RSI_14'] = ta.momentum.rsi(close, window=14)
    data['MACD'] = ta.trend.macd(close)
    data['MACD_Signal'] = ta.trend.macd_signal(close)
    data['MACD_Diff'] = ta.trend.macd_diff(close)
    
    # --- Volatility ---
    data['Bollinger_High'] = ta.volatility.BollingerBands(close).bollinger_hband()
    data['Bollinger_Low'] = ta.volatility.BollingerBands(close).bollinger_lband()
    data['Bollinger_Bandwidth'] = ta.volatility.BollingerBands(close).bollinger_wband()
    
    # --- Volume-based Indicators ---
    data['OBV'] = ta.volume.on_balance_volume(close, volume)
    data['MFI'] = ta.volume.money_flow_index(high=data['High'], 
                                             low=data['Low'], 
                                             close=close, 
                                             volume=volume, 
                                             window=14)
    return data

# Dashboard app page layout
st.set_page_config(layout='wide')
st.title('Real-Time Stock Dashboard')

# Sidebar for user input parameters
st.sidebar.header('Chart Parameters')
ticker = st.sidebar.text_input('Ticker', 'VNA.DE')
time_period = st.sidebar.selectbox('Time Period', ['5d', '1mo', '3mo', '6mo', '1y', '5y', 'max'])
chart_type = st.sidebar.selectbox('Chart Type', ['Candlestick', 'Line'])
indicators = st.sidebar.multiselect(
    'Technical Indicators',
    [
        'SMA 20',
        'EMA 20',
        'RSI 14',
        'SMA 50',
        'EMA 50',
        'MACD',
        'Bollinger Bands',
        'OBV',
        'MFI'
    ],
    default=['SMA 20', 'EMA 20', 'RSI 14']  # default selection
)

# Interval Mapping
interval_mapping = {
    '5d': '5m',
    '1mo': '1h',
    '3mo': '1d',
    '6mo': '1d',
    '1y': '1wk',
    '5y': '1mo',
    'max': '1mo',
}

time_period_mapping = {
    '5d':5,
    '1mo':30,
    '3mo':90,
    '6mo':180,
    '1y':365,
    '5y':365*5,
    'max':365*5
}

# Update dashboard based on user inputs
if st.sidebar.button('Update'):
    data = fetch_stock_data(ticker, time_period_mapping[time_period], interval_mapping[time_period])
    if data is not None:
        data = process_data(data)
        data = add_technical_indicators(data)
        last_close, change, pct_change, high, low, volume = calculate_metrics(data)

        # Display metrics
        st.metric(label=f"{ticker} Last Price", value=f"{last_close:.2f} USD", delta=f"{change:.2f} ({pct_change:.2f}%)")
        col1, col2, col3 = st.columns(3)
        col1.metric('High', f"{high:.2f} USD")
        col2.metric('Low', f"{low:.2f} USD")
        col3.metric('Volume', f"{volume:,}")

        # Plot the Stock Price Chart
        fig = go.Figure()
        if chart_type == 'Candlestick':
            fig.add_trace(go.Candlestick(x=data['Datetime'],
                                         open=data['Open'],
                                         high=data['High'],
                                         low=data['Low'],
                                         close=data['Close']))
        else:
            fig = px.line(data, x='Datetime', y='Close')

        # Add selected technical indicators to chart
        for indicator in indicators:
            if indicator == 'SMA 20':
                fig.add_trace(go.Scatter(x=data['Datetime'], y=data['SMA_20'], name='SMA 20'))
            elif indicator == 'EMA 20':
                fig.add_trace(go.Scatter(x=data['Datetime'], y=data['EMA_20'], name='EMA 20'))
            elif indicator == 'RSI 14':
                fig.add_trace(go.Scatter(x=data['Datetime'], y=data['RSI_14'], name='RSI 14', yaxis="y2"))
            elif indicator == 'SMA 50':
                fig.add_trace(go.Scatter(x=data['Datetime'], y=data['SMA_50'], name='SMA 50'))
            elif indicator == 'EMA 50':
                fig.add_trace(go.Scatter(x=data['Datetime'], y=data['EMA_50'], name='EMA 50'))
            elif indicator == 'MACD':
                fig.add_trace(go.Scatter(x=data['Datetime'], y=data['MACD'], name='MACD', yaxis="y2"))
            elif indicator == 'Bollinger Bands':
                fig.add_trace(go.Scatter(x=data['Datetime'], y=data['Bollinger_Bandwidth'], name='Bollinger Bands', yaxis="y2"))
            elif indicator == 'OBV':
                fig.add_trace(go.Scatter(x=data['Datetime'], y=data['OBV'], name='OBV', yaxis="y2"))
            elif indicator == 'MFI':
                fig.add_trace(go.Scatter(x=data['Datetime'], y=data['OBV'], name='MFI', yaxis="y2"))
            

        # Formatting of the chart
        fig.update_layout(title=f"{ticker} {time_period.upper()} Chart",
                          xaxis_title='Time',
                          yaxis_title='Price (USD)',
                          yaxis2=dict(title='RSI', overlaying='y', side='right', showgrid=False),
                          height=600)
        st.plotly_chart(fig, use_container_width=True)

        # Display historical data & technical indicators
        st.subheader('Historical Data')
        st.dataframe(data[['Datetime', 'Open', 'High', 'Low', 'Close', 'Volume']])

        st.subheader('Technical Indicators')
        st.dataframe(data[['Datetime', 'SMA_20', 'EMA_20', 'RSI_14', 'SMA_50', 'EMA_50', 'MACD', 'MACD_Signal', 'MACD_Diff', 'Bollinger_High', 'Bollinger_Low', 'Bollinger_Bandwidth', 'OBV', 'MFI']])

# Real-time stock prices of selected symbols in sidebar
st.sidebar.header('Real-Time Stock Prices')
stock_symbols = ['VNA.DE', 'DAX']
for symbol in stock_symbols:
    real_time_data = fetch_stock_data(symbol, time_period_mapping['5d'], '5m')
    if real_time_data is not None:
        real_time_data = process_data(real_time_data)
        last_price = real_time_data['Close'].iloc[-1]
        change = last_price - real_time_data['Open'].iloc[0]
        pct_change = (change / real_time_data['Open'].iloc[0]) * 100
        st.sidebar.metric(f"{symbol}", f"{last_price:.2f} USD", f"{change:.2f} ({pct_change:.2f}%)")

# Sidebar information section
st.sidebar.subheader('About')
st.sidebar.info('This dashboard provides real-time stock data and technical indicators for various time periods.')