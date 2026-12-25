# Week 10 | Sankarshan C N | P74

## What I learned this week

I built a Streamlit and Plotly dashboard to forecast weekly sales, compare models and investigate unusual revenue patterns. I used chronological validation to select ARIMA and tested Prophet on 1,235 NIFTY 50 observations. I learned how checking a simple benchmark can change the interpretation of a model. The last observed close produced a much smaller market forecast error than Prophet.

## Challenges faced

I found missing December observations in three yearly market exports. I added the missing dates, removed matching duplicates and checked for conflicting values. I also excluded incomplete sales weeks and separated validation from testing. I investigated the flat ARIMA forecast and learned why its prediction interval widens even when the point estimate stays constant.
