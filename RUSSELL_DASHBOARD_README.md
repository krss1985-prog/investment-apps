# Russell 2000 Investment Dashboard

## Oversikt
Separat dashboard for Russell 2000 investment analyse med InvestmentScore Engine.

## Bruk

### 1. Generer data først
Kjør hovedappen og lag ranking:
```powershell
c:\Users\Admin\Downloads\cycle_mvp_astro\venv\Scripts\python.exe -m streamlit run app.py
```

- Velg Universe: "russell2000"
- Klikk "Run ranking"
- Dette genererer `reports/ranking.csv`

### 2. Start dashboarden
```powershell
c:\Users\Admin\Downloads\cycle_mvp_astro\venv\Scripts\python.exe -m streamlit run russell_invest_dashboard.py
```

## Visningsmodus

### 1. Top-20 (alle faser)
- Sortert på InvestmentScore
- Viser beste aksjer uavhengig av fase
- Bruk slider for å filtrere min score

### 2. Bottom-fase gunners
🔵 **Long-kandidater**
- Phase = Bottom (0-25% av range)
- Deep discount aksjer
- Hold: 12-36 måneder
- Sortert: InvestmentScore → Total → MTF

### 3. Mid-range momentum
🟢 **Momentum/swing**
- Phase = Mid (25-75% av range)
- Ikke billig, men momentum
- Hold: 3-12 måneder
- Sortert: InvestmentScore → Total → MTF

### 4. ATH-risiko (blowoff)
🔴 **Risk management**
- Phase = ATH (75-100%+ av range)
- Nær all-time high
- Vurder: Profit-taking, hedging
- Sortert: Nærmest ATH → InvestmentScore

### 5. Short-kandidater (ATH + lav kvalitet)
📉 **Short/hedge-kandidater**
- Phase = ATH
- InvestmentScore ≤ 40 (Avoid/Strong Avoid)
- DrawdownATH ≥ -15% (maks 15% under ATH)
- Sortert: Nærmest ATH → Lavest score

**Bruksområder:**
- Direct shorts (bear market)
- Put spreads
- Portfolio hedging
- Covered calls (hvis du eier)

## Metrics forklaring

### InvestmentScore (0-100)
Kombinerer:
- Phase (35%): Bottom vs ATH
- MTF (25%): Macro cycle position
- Astro (20%): Turn alignment
- Analog (20%): Historical year context

### Ratings
- **Strong Buy** (70-100): Bottom + Bottom-year + bullish astro
- **Buy** (50-69): Solid setup, good for 6-12 month holds
- **Hold** (35-49): Neutral/mixed signals
- **Avoid** (20-34): High risk, weak setup
- **Strong Avoid** (0-19): ATH + Top-year + bearish

**Note**: Hvis du fortsatt ikke ser Buy/Strong Buy kandidater, betyr det at hele universet er late-cycle eller high-risk på modellens logikk. Dette er faktisk et ærlig signal fra systemet.

### PhasePos
0-100 hvor aksjen er i range:
- 0-25: Bottom (billig)
- 25-75: Mid (momentum)
- 75-100: ATH (dyr)

### DrawdownATH
% under all-time high (10 år):
- -2%: Veldig nær ATH (farlig eller breakout)
- -50%: Halvparten ned fra ATH (billig)
- -80%: Deep discount (enten dead eller snart revival)

## Tips

### For Long (Bottom-fase)
1. InvestmentScore > 50 (minst Buy rating)
2. DrawdownATH < -40% (deep discount)
3. PhaseLabel = Bottom
4. AnalogYearLabel = Bottom-Year (bonus)
5. MTF > 50 (bullish cycle)

### For Short (ATH + lav kvalitet)
1. InvestmentScore < 30 (Avoid/Strong Avoid)
2. DrawdownATH > -10% (veldig nær topp)
3. PhaseLabel = ATH
4. AnalogYearLabel = Top-Year (bonus)
5. TurnBias = Low (bearish astro)

## Tuning

### Hvis alle scores er lave (< 50):
Dette kan bety:
1. **Late cycle**: Hele markedet er i sen fase (ærlig signal!)
2. **For strenge vekter**: Juster INVEST_WEIGHTS i `cycle_app/investment.py`
3. **Astro/MTF for bearish**: Sjekk at astro_score og mtf_score ikke er systematisk lave

### Hvis du vil justere vektene:
I `cycle_app/investment.py`, endre:
```python
INVEST_WEIGHTS = {
    "phase": 0.40,      # Øk for å gi mer vekt til bunn-fase
    "mtf": 0.20,        # Senk hvis MTF er systematisk lav
    "astro": 0.20,      
    "analog": 0.20      
}
```

## Oppdatering
Dashboard leser automatisk siste `reports/ranking.csv`.
For å oppdatere data:
1. Gå til hovedappen (app.py)
2. Kjør "Run ranking" på nytt
3. Refresh russell_invest_dashboard.py (F5)
