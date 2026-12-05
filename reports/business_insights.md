# Business Insights Report

*All numbers below are computed from the SQLite database by the SQL files in `sql/kpis/`. Where the data cannot support a conclusion, the report says so.*

## 1. Headline KPIs

| KPI | Value |
|---|---|
| Properties | 12,500 |
|   of which with ≥1 recorded sale | 12,435 |
| Transactions | 100,000 |
| Total sales value | $85.65B |
| Average sale price | 856,474 |
| Median sale price | 658,774 |
| Sale price range | 85,000 – 2,399,926 |
| Clients (records) | 12,500 |
|   of which appear in ≥1 sale | 12,431 |
| Agents (records) | 12,500 |
|   of which closed ≥1 sale | 12,440 |
| Offers | 12,500 |
| Accepted offers | 3,152 |
| Offer acceptance rate – accepted ÷ all offers | 25.22% |
| Offer acceptance rate – accepted ÷ (accepted + rejected) | 48.78% |
| Transaction period | 2021-01-06 → 2026-08-26 |

"Sales value" is the sum of `sale_price`. The dataset has no commission or cost data, so agency revenue, margin, CAC, ROI and lead conversion are **not** reported.

## 2. Sales over time

| sale_year | transactions | total_sales_value | avg_sale_price | median_sale_price | months_with_sales | yoy_sales_value_pct |
|---|---|---|---|---|---|---|
| 2021 | 14,345 | 12,265,352,457 | 855,026 | 665,151 | 12 | – |
| 2022 | 19,816 | 17,119,714,091 | 863,934 | 678,078 | 12 | +39.6% |
| 2023 | 19,483 | 16,483,117,326 | 846,026 | 638,851 | 12 | -3.7% |
| 2024 | 20,092 | 17,293,035,587 | 860,693 | 667,747 | 12 | +4.9% |
| 2025 | 19,588 | 16,804,511,071 | 857,898 | 652,244 | 12 | -2.8% |
| 2026 | 6,676 | 5,681,695,071 | 851,063 | 647,730 | 8 | – |

* **Stable 2022–2025.** In the four full years 2022–2025, annual transactions stay between 19,483 and 20,092 (a spread of 3.1% of the mean)
  and annual sales value between $16.48B and $17.29B. Average sale price stays within $846,026 – $863,934.
* **2021 and 2026 are edge years, not trends.** 2021 shows 14,345 transactions (+40% growth into 2022) and 2026 only covers 8 months
  (to 2026-08-26). Like-for-like (1 Jan – 08-26) 2026 shows -48% sales value versus 2025.
  The data-quality work shows why: every sale is dated 0–240 days after its property's creation date and properties were created only between 2021 and 2025, so volume must ramp up in 2021 and tail off in 2026.
  **These movements should not be read as market growth or decline.**

![Yearly sales](figures/business/02_yearly_sales.png)
![Monthly trend](figures/business/03_monthly_trend.png)

## 3. Prices

* The sale-price distribution is right-skewed: mean 856,474 vs median 658,774.
* Sales of $1M or more are 37.2% of transactions but 71.5% of total sales value; sales under $250K are 26.7% of transactions and 4.3% of value.
* No price outliers exist under the 1.5×IQR rule; all amounts sit between 85,000 and 2,399,926.
* **Sale price is not related to the property's recorded price** (Spearman ρ ≈ 0), so no sale-to-price ratio or price-appreciation analysis is offered.

| price band | transactions | share_of_transactions_pct | total_sales_value | share_of_sales_value_pct |
|---|---|---|---|---|
| 1) < 250k | 26,667 | 26.7% | 3,725,346,812 | 4.3% |
| 2) 250k - 500k | 15,835 | 15.8% | 5,786,732,429 | 6.8% |
| 3) 500k - 750k | 11,183 | 11.2% | 6,930,763,383 | 8.1% |
| 4) 750k - 1M | 9,118 | 9.1% | 7,937,378,014 | 9.3% |
| 5) 1M - 1.5M | 15,399 | 15.4% | 19,106,482,088 | 22.3% |
| 6) 1.5M - 2M | 12,671 | 12.7% | 22,104,275,633 | 25.8% |
| 7) 2M+ | 9,127 | 9.1% | 20,056,447,245 | 23.4% |

## 4. Property type, location and payment method

* **Property type.** duplex accounts for 36.0% of sales value because it is 35.8% of all transactions;
  average sale prices differ by only 1.7% between the highest and lowest type. Differences in the sale-price distribution between types are **not statistically significant** (Kruskal-Wallis p = 0.825).
* **Location.** The top 5 cities (New York, Los Angeles, Chicago, Dallas, Houston) account for 46.8% of sales value; New York alone is 16.4%.
  City ranking follows the number of properties/transactions, not price level: average sale price differs by only 6.0% across the 22 cities (Kruskal-Wallis p = 0.654, not statistically significant).
* **Payment method.** fha_loan is the most common (40.8% of transactions); average prices differ by 2.4% between methods (p = 0.350, not statistically significant).

| property_type | properties_listed | transactions | total_sales_value | share_of_sales_value_pct | avg_sale_price | median_sale_price |
|---|---|---|---|---|---|---|
| duplex | 4,422 | 35,819 | 30,839,314,052 | 36.0% | 860,976 | 665,177 |
| single_family | 1,759 | 14,528 | 12,410,383,516 | 14.5% | 854,239 | 648,405 |
| condo | 1,443 | 11,231 | 9,581,297,365 | 11.2% | 853,112 | 654,888 |
| townhouse | 1,200 | 9,492 | 8,077,902,721 | 9.4% | 851,022 | 653,912 |
| co_op | 1,046 | 8,487 | 7,206,103,930 | 8.4% | 849,076 | 649,511 |
| land | 958 | 7,663 | 6,563,532,066 | 7.7% | 856,523 | 664,572 |
| multi_family | 873 | 6,763 | 5,774,881,176 | 6.7% | 853,893 | 662,606 |
| manufactured | 799 | 6,017 | 5,194,010,776 | 6.1% | 863,223 | 670,107 |

![Property types](figures/business/07_property_type_performance.png)
![Locations](figures/business/05_sales_by_location.png)

## 5. Offers

* 12,500 offers: 3,310 rejected, 3,152 accepted, 2,683 countered, 2,380 submitted (no recorded outcome) and 975 withdrawn.
* **Acceptance rate: 25.2% of all offers**, or **48.8% of offers with a recorded accept / reject decision**. The second definition ignores submitted, countered and withdrawn offers.
* Acceptance (decided) by year ranges 47.4%–52.1% and by property type 46.1%–51.2%;
  chi-square tests find the differences **not statistically significant** by year (p = 0.62), **not statistically significant** by property type (p = 0.86) and **not statistically significant** by city (p = 0.32).
* **Offers cannot be linked to sales**: only a tiny fraction of accepted offers has a matching transaction for the same client and property, so offer→sale conversion is not computed.

| status | offers | share_of_offers_pct | avg_offer_amount | avg_offer_to_property_price_ratio |
|---|---|---|---|---|
| rejected | 3,310 | 26.5% | 850,091 | 2.60 |
| accepted | 3,152 | 25.2% | 843,014 | 2.53 |
| countered | 2,683 | 21.5% | 853,889 | 2.60 |
| submitted | 2,380 | 19.0% | 838,556 | 2.47 |
| withdrawn | 975 | 7.8% | 855,673 | 2.73 |

![Acceptance](figures/business/12_offer_acceptance_segments.png)

## 6. Agents

* Agent attribution uses `transactions.agent_id` (valid for 100% of sales). 12,440 of 12,500 agents closed at least one sale.
* Sales value is concentrated: the top decile of agents holds 33.4% of value and the top two deciles 48.6%.
  The most active agent (Hortense Borer, id 1) has 826 sales (0.82% of value); the median agent with a sale has 6.
  Activity is strongly tied to the ID number: Spearman ρ between ID and number of sales is -0.67 for agents, -0.67 for properties and -0.68 for clients (lower IDs have more sales).
  Rankings therefore reflect this structural skew; **no performance, conversion or quality judgement is made**.
* Agency-level performance is **excluded**: agent–agency tenures cover only a minority of sales (see Data Quality Report).

![Agents](figures/business/14_agent_performance.png)

## 7. Clients

* 12,500 client records; 12,431 appear in at least one sale and 69 do not.
  The median client with a sale appears in 6 sales; 79.0% of clients appear in 2–10 sales and 4.2% in 21 or more.
* The data holds only name, e-mail, phone and a record-creation timestamp, so demographic, budget or geographic client segmentation is **not possible**. E-mail providers: yahoo.com 33.9%, gmail.com 33.1%, hotmail.com 33.0%.
* `clients.created_at` is not a reliable first-activity date (many sales and offers precede it), so cohort / retention analysis is not done.

![Clients](figures/eda/09_client_overview.png)

## 8. Predicting offer acceptance

A model experiment found **no reliable signal** – see `model_evaluation.md`. The available fields do not predict whether an offer is accepted; no model output should be used operationally.

## What the data does not support

Price-per-area, bedrooms/baths, year built, geocoordinates, commissions, agency revenue, marketing spend, lead sources, days on market, offer→sale conversion,
list-to-sale price ratios, neighbourhood and agency analyses, client demographics and customer lifetime value.
