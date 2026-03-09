import pandas as pd

df = pd.read_csv('reports/ranking.csv')
etsy = df[df['Ticker'] == 'ETSY'].iloc[0]

print('=' * 60)
print('ETSY FROM RANKING.CSV')
print('=' * 60)
print(f'PhaseLabel: {etsy["PhaseLabel"]}')
print(f'PhasePos: {etsy["PhasePos"]:.4f}')  
print(f'DrawdownATH: {etsy["DrawdownATH"]:.2f}%')
print(f'InvestmentScore: {etsy["InvestmentScore"]:.2f}')
print()

# Show all columns
print('All columns:')
print(df.columns.tolist())
