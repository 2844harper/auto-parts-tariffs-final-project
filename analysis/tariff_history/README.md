# U.S. import duty exposure, 2022–2025

Open tariff_exposure_2022_2025.html in a browser. The dropdown shows each product's monthly World series alongside its four largest origins by 2024 customs value. The sourcing heatmap shows fixed 2024 shares. Empty chart points indicate undefined rates or missing observations.

The duty rate shown is 100 × calculated duties ÷ customs value. Annual results divide the sum of duties by the sum of customs value, so larger import months get more weight. Changes can reflect tariff policy, preferences, or shifts in the country and product mix. The data describe U.S. imports and do not identify Tesla-specific suppliers. Source: [USITC DataWeb](https://dataweb.usitc.gov/).

The monthly CSV includes customs value, calculated duties, matched World customs value, duty_rate_pct (percentage units), and import_share (fraction). A zero customs value leaves the duty rate blank. The baseline CSV uses each country's total 2024 customs value divided by the same product's World total, as a fraction. Shares sum to 1 by product. Use them as national sourcing proxies for the scenario model.

All 11 categories had higher annual duty rates in 2025 than in 2024. Suspension rose from 6.15% to 20.55%. Traction batteries rose from 9.61% to 23.43%. China supplied 65.48% of 2024 U.S. import value in the traction battery category, followed by Japan (13.09%) and Hungary (12.02%).

The gearbox example in the team document uses an illustrative assumption. The current exports do not include a gearbox category, so no historical gearbox rate or baseline share is reported here.
Open share_trends_2022_2025.html for each origin's monthly share of U.S. imports. Shares use the World total of the same month as the denominator. China's share of U.S. traction battery imports declined from mid-2024, while Japan's rose. Hungary and South Korea were near 0% until 2024, then reached sizable shares, but both fluctuated widely from month to month.
## Rebuild

```bash
python -m pip install -r requirements.txt
python analysis/tariff_history/analyze.py --out analysis/tariff_history
```
