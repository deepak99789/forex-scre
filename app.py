import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go

st.set_page_config(layout="wide")
st.title("Forex Supply–Demand LBL Screener + UI")

# ---------------- FOREX PAIRS ----------------
pairs = {
    "EURUSD":"EURUSD=X","GBPUSD":"GBPUSD=X","USDJPY":"USDJPY=X",
    "USDCHF":"USDCHF=X","AUDUSD":"AUDUSD=X","USDCAD":"USDCAD=X",
    "NZDUSD":"NZDUSD=X","EURGBP":"EURGBP=X","EURJPY":"EURJPY=X",
    "GBPJPY":"GBPJPY=X","AUDJPY":"AUDJPY=X","CADJPY":"CADJPY=X",
    "CHFJPY":"CHFJPY=X","EURAUD":"EURAUD=X","GBPAUD":"GBPAUD=X",
    "XAUUSD (Gold)":"XAUUSD=X","XAGUSD (Silver)":"XAGUSD=X"
}

# ---------------- TIMEFRAMES ----------------
timeframes = {
    "1m":"1m","5m":"5m","15m":"15m","30m":"30m","1H":"60m",
    "2H":"2h","4H":"4h","6H":"6h","8H":"8h","10H":"10h","12H":"12h",
    "1D":"1d"
}

# ---------------- UI CONTROLS ----------------
mode = st.radio("Mode", ["Single Pair","Scanner"])
tf_name = st.selectbox("Timeframe", list(timeframes.keys()))
interval = timeframes[tf_name]

zone_type = st.radio("Zone Type", ["All","Fresh","Tested"])
strength_filter = st.selectbox("Strength", ["All","BASE","STRONG","SUPER"])

boring_pct = st.slider("Boring %",10,60,50)
explosive_pct = st.slider("Explosive %",50,90,70)
follow_pct = st.slider("Follow %",30,70,50)

# ---------------- RESAMPLE ----------------
def resample_df(df, rule):
    return df.resample(rule).agg({
        "Open":"first","High":"max","Low":"min",
        "Close":"last","Volume":"sum"
    }).dropna()

# ---------------- BODY % ----------------
def add_body_pct(df):
    df["range"] = df["High"] - df["Low"]
    df["body"] = (df["Close"] - df["Open"]).abs()
    df["body_pct"] = (df["body"]/df["range"])*100
    return df

# ---------------- FRESH / TESTED ----------------
def is_tested(df, idx, zh, zl):
    future = df.iloc[idx+1:]
    for _, r in future.iterrows():
        if r["Low"] <= zh and r["High"] >= zl:
            return True
    return False

# ---------------- PATTERN ----------------
def find_patterns(df):
    df["boring"] = df["body_pct"] <= boring_pct
    df["explosive"] = df["body_pct"] >= explosive_pct
    df["follow"] = df["body_pct"] >= follow_pct

    signals=[]
    for i in range(6,len(df)):
        leg_in = df["explosive"].iloc[i-5] or df["explosive"].iloc[i-4]

        base_cluster = (
            df["boring"].iloc[i-3] +
            df["boring"].iloc[i-4] +
            df["boring"].iloc[i-5]
        )

        leg1 = df["explosive"].iloc[i-2]
        f1 = df["follow"].iloc[i-1]
        f2 = df["follow"].iloc[i]

        if leg_in and base_cluster>=1 and leg1:
            strength="BASE"
            if f1: strength="STRONG"
            if f1 and f2: strength="SUPER"

            zh = df["High"].iloc[i-2]
            zl = df["Low"].iloc[i-2]
            tested = is_tested(df,i,zh,zl)

            if zone_type=="Fresh" and tested: continue
            if zone_type=="Tested" and not tested: continue
            if strength_filter!="All" and strength!=strength_filter: continue

            signals.append({
                "Date":df.index[i],
                "Price":df["Close"].iloc[i],
                "Strength":strength,
                "Tested":tested
            })
    return signals

# ---------------- DATA FETCH ----------------
def fetch_data(symbol):
    custom_hours=["2h","4h","6h","8h","10h","12h"]
    fetch_interval=interval
    period="1y"

    if interval in custom_hours:
        fetch_interval="60m"
        period="2y"

    df=yf.download(symbol,period=period,interval=fetch_interval)
    df.dropna(inplace=True)

    if interval in custom_hours:
        df=resample_df(df,interval.upper())

    return add_body_pct(df)

# ---------------- SINGLE MODE ----------------
if mode=="Single Pair":
    pair_name=st.selectbox("Pair", list(pairs.keys()))
    symbol=pairs[pair_name]

    df=fetch_data(symbol)
    signals=find_patterns(df)

    fig=go.Figure(data=[go.Candlestick(
        x=df.index,open=df["Open"],
        high=df["High"],low=df["Low"],close=df["Close"]
    )])

    for s in signals:
        color="purple"
        if s["Strength"]=="STRONG": color="orange"
        if s["Strength"]=="SUPER": color="red"

        fig.add_annotation(
            x=s["Date"], y=s["Price"],
            text=s["Strength"],
            showarrow=True, arrowcolor=color
        )

    fig.update_layout(height=600)
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(pd.DataFrame(signals))

# ---------------- SCANNER MODE ----------------
else:
    selected=st.multiselect("Pairs", list(pairs.keys()),
                            default=["EURUSD","GBPUSD","USDJPY"])
    results=[]

    for p in selected:
        df=fetch_data(pairs[p])
        signals=find_patterns(df)
        if signals:
            last=signals[-1]
            results.append({
                "Pair":p,
                "Strength":last["Strength"],
                "Date":last["Date"],
                "Price":last["Price"],
                "Tested":last["Tested"]
            })

    st.subheader("Scanner Results")
    st.dataframe(pd.DataFrame(results))
