import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd

# ----------------------------
# Config / numerical safety
# ----------------------------
EPS = 1e-12  # prevents divide-by-zero without materially affecting results

st.set_page_config(page_title="Kirana Store Optimizer", page_icon="🏪", layout="wide")

# HEADER
st.title("🏪 Kirana Store Inventory Optimizer")
st.markdown("""
**Optimize inventory for Indian neighborhood stores**  
All parameters available. Use toggles to enable/disable features.
""")

# SIDEBAR - PRODUCT TYPE SELECTOR (for defaults only)
st.sidebar.header("🛒 Product Type (Pre-fills Defaults)")

product_type = st.sidebar.selectbox(
    "Select to auto-fill typical values:",
    [
        "Custom (Manual Entry)",
        "🍚 Dry Goods (Rice, Lentils)",
        "🍞 Branded Items (Biscuits, Detergent)",
        "🍅 Fresh Produce (Vegetables, Fruits)",
        "🥚 Fragile Items (Eggs, Bottles)"
    ]
)

# SET DEFAULTS BASED ON PRODUCT TYPE
if product_type == "🍚 Dry Goods (Rice, Lentils)":
    defaults = {
        "demand": 1000.0,
        "fixed": 100.0,
        "unit": 10.0,
        "holding_rate": 0.25,   # 25%
        "lead": 2,
        "backorder": 100.0,     # high-ish
        "shelf": 365,
        "defect": 0.0
    }
elif product_type == "🍞 Branded Items (Biscuits, Detergent)":
    defaults = {
        "demand": 1000.0,
        "fixed": 100.0,
        "unit": 10.0,
        "holding_rate": 0.25,
        "lead": 2,
        "backorder": 30.0,
        "shelf": 180,
        "defect": 0.02
    }
elif product_type == "🍅 Fresh Produce (Vegetables, Fruits)":
    defaults = {
        "demand": 1000.0,
        "fixed": 50.0,
        "unit": 5.0,
        "holding_rate": 0.30,
        "lead": 1,
        "backorder": 20.0,
        "shelf": 5,
        "defect": 0.10
    }
elif product_type == "🥚 Fragile Items (Eggs, Bottles)":
    defaults = {
        "demand": 1000.0,
        "fixed": 100.0,
        "unit": 10.0,
        "holding_rate": 0.25,
        "lead": 2,
        "backorder": 50.0,
        "shelf": 30,
        "defect": 0.05
    }
else:  # Custom
    defaults = {
        "demand": 1000.0,
        "fixed": 100.0,
        "unit": 10.0,
        "holding_rate": 0.25,
        "lead": 2,
        "backorder": 50.0,
        "shelf": 365,
        "defect": 0.0
    }

st.sidebar.markdown("---")
st.sidebar.header("📋 Parameters (with sane-only limits)")
st.sidebar.info(
    "💡 Backorders are controlled by a toggle + penalty.\n"
    "• Backorder penalty **0** means 'no penalty' (EOQB is not valid at 0)\n"
    "• Holding rate accepts tiny % (e.g., 0.00001%) up to 100%\n"
    "• Lead time can be 0\n"
    "• Shelf life 365 = non-perishable\n"
    "• Defects 0% = none"
)

# ----------------------------
# Inputs
# ----------------------------
annual_demand = st.sidebar.number_input(
    "Annual Demand (units/year)",
    min_value=0.0,
    value=float(defaults["demand"]),
    step=50.0,
    format="%.4f"
)

fixed_cost = st.sidebar.number_input(
    "Fixed Order Cost (₹)",
    min_value=0.0,
    value=float(defaults["fixed"]),
    step=10.0,
    format="%.4f"
)

unit_cost = st.sidebar.number_input(
    "Unit Purchase Cost (₹)",
    min_value=0.0,
    value=float(defaults["unit"]),
    step=1.0,
    format="%.4f"
)

holding_rate_pct = st.sidebar.number_input(
    "Holding Cost Rate (%/year)",
    min_value=0.0,
    max_value=100.0,
    value=float(defaults["holding_rate"] * 100),
    step=0.01,
    format="%.6f",
    help="Example: 0.00001 = 0.00001% (very small). Max is 100%."
)
holding_rate = holding_rate_pct / 100.0

# Use EPS to keep EOQ math stable if holding_rate or unit_cost is 0
holding_cost_true = holding_rate * unit_cost
holding_cost = max(holding_cost_true, EPS)
st.sidebar.write(f"**Holding Cost (h):** ₹{holding_cost_true:.8f}/unit/year")

lead_time_days = st.sidebar.number_input(
    "Lead Time (days)",
    min_value=0,
    value=int(defaults["lead"]),
    step=1
)

st.sidebar.markdown("---")
st.sidebar.subheader("🔄 Backorders")

allow_backorders = st.sidebar.checkbox(
    "Allow backorders?",
    value=(defaults["backorder"] > 0)
)

backorder_penalty = st.sidebar.number_input(
    "Backorder Penalty (₹/unit/year)",
    min_value=0.0,
    value=float(defaults["backorder"]),
    step=1.0,
    format="%.6f",
    help="Used only if 'Allow backorders' is checked. Must be > 0 for EOQB formulas."
)

if allow_backorders and backorder_penalty <= 0:
    st.sidebar.warning("Backorders enabled but penalty is 0. EOQB is not valid at 0; switching backorders OFF for calculations.")
    allow_backorders = False

st.sidebar.markdown("---")
st.sidebar.subheader("⏳ Perishability")

apply_perishability = st.sidebar.checkbox(
    "Apply shelf-life constraint?",
    value=(defaults["shelf"] < 365)
)

shelf_life_days = st.sidebar.number_input(
    "Shelf Life (days)",
    min_value=1,
    value=int(defaults["shelf"]),
    step=1,
    help="365 days = non-perishable"
)

st.sidebar.markdown("---")
st.sidebar.subheader("❌ Defects")

apply_defects = st.sidebar.checkbox(
    "Apply defects?",
    value=(defaults["defect"] > 0)
)

defect_rate_pct = st.sidebar.number_input(
    "Defect Rate (%)",
    min_value=0.0,
    max_value=100.0,
    value=float(defaults["defect"] * 100),
    step=0.1,
    format="%.6f",
    help="Typed input. Example: 0.00001 = 0.00001% defects."
)
defect_rate = defect_rate_pct / 100.0

supplier_refund = st.sidebar.radio(
    "Supplier refunds defects?",
    ["No", "Yes"],
    index=1 if False else 0  # keep default as "No"
)

# If defects toggle is off, force defect_rate to 0 for calculations
if not apply_defects:
    defect_rate = 0.0

gamma = max(1.0 - defect_rate, EPS)  # yield (avoid 0)
if defect_rate > 0:
    st.sidebar.info(f"💡 Yield: {gamma * 100:.4f}%")

# ----------------------------
# Guardrails for degenerate inputs
# ----------------------------
if annual_demand <= 0:
    st.warning("Annual demand is 0, so EOQ/EOQB results are not meaningful. Increase demand to compute results.")
    st.stop()

# ----------------------------
# CALCULATE MODELS
# ----------------------------

# Reorder point (simple deterministic)
reorder_point = annual_demand * (lead_time_days / 365.0)

# 1) Classic EOQ
Q_eoq = np.sqrt((2.0 * fixed_cost * annual_demand) / holding_cost)
cost_eoq = np.sqrt(2.0 * fixed_cost * annual_demand * holding_cost)  # ordering+holding only
T_eoq = Q_eoq / annual_demand

# 2) EOQB (only if allowed)
if allow_backorders:
    # EOQB formulas assume backorder_penalty > 0
    x_eoqb = holding_cost / (holding_cost + backorder_penalty)  # "backorder fraction" style metric
    Q_eoqb = Q_eoq * np.sqrt((holding_cost + backorder_penalty) / backorder_penalty)
    cost_eoqb = cost_eoq * np.sqrt(backorder_penalty / (holding_cost + backorder_penalty))
    T_eoqb = Q_eoqb / annual_demand
else:
    x_eoqb = 0.0
    Q_eoqb = Q_eoq
    cost_eoqb = cost_eoq
    T_eoqb = T_eoq

# 3) Perishability constraint
shelf_life_years = shelf_life_days / 365.0
max_before_spoil = annual_demand * shelf_life_years

# ----------------------------
# Base model selection (explicit)
# ----------------------------
if allow_backorders:
    Q_base = Q_eoqb
    cost_base = cost_eoqb
    T_base = T_eoqb
    base_model = "EOQB"
    has_backorders = True
else:
    Q_base = Q_eoq
    cost_base = cost_eoq
    T_base = T_eoq
    base_model = "Classic EOQ"
    has_backorders = False

# ----------------------------
# Apply defects
# ----------------------------
if defect_rate > 0:
    if supplier_refund == "Yes":
        # Assumption: supplier refunds/replaces defects → costs unchanged, order more to hit good-unit target
        Q_final = Q_base / gamma
        cost_final = cost_base
    else:
        # Assumption: no refund → effective holding increases because usable yield is lower
        h_adj = holding_cost / gamma

        if has_backorders:
            # EOQB with adjusted holding, then inflate by yield
            Q_temp = np.sqrt((2.0 * fixed_cost * annual_demand) / h_adj)
            Q_final = Q_temp * np.sqrt((h_adj + backorder_penalty) / backorder_penalty) / gamma
            cost_final = np.sqrt(2.0 * fixed_cost * annual_demand * h_adj) * np.sqrt(
                backorder_penalty / (h_adj + backorder_penalty)
            )
        else:
            # EOQ with adjusted holding, then inflate by yield
            Q_temp = np.sqrt((2.0 * fixed_cost * annual_demand) / h_adj)
            Q_final = Q_temp / gamma
            cost_final = np.sqrt(2.0 * fixed_cost * annual_demand * h_adj)

    has_defects = True
else:
    Q_final = Q_base
    cost_final = cost_base
    has_defects = False

# ----------------------------
# Apply perishability constraint (if enabled)
# ----------------------------
is_perishability_constrained = False
if apply_perishability and shelf_life_days < 365:
    if Q_final > max_before_spoil:
        Q_constrained = max_before_spoil
        Q_constrained = max(Q_constrained, EPS)

        # Recompute classic EOQ cost components at constrained Q (ordering+holding)
        # NOTE: This ignores backorder/defect-structure in the constrained scenario (simple & transparent).
        cost_final = (annual_demand / Q_constrained) * fixed_cost + (Q_constrained / 2.0) * holding_cost
        is_perishability_constrained = True
    else:
        Q_constrained = Q_final
else:
    Q_constrained = Q_final

Q_optimal = max(Q_constrained, EPS)
T_optimal = Q_optimal / annual_demand

# ----------------------------
# Label the resulting model
# ----------------------------
model_parts = []
if has_backorders:
    model_parts.append("Backorders")
if has_defects:
    model_parts.append("Defects")
if is_perishability_constrained:
    model_parts.append("Perishability")

if len(model_parts) == 0:
    model_name = "Classic EOQ"
else:
    model_name = "EOQ with " + " + ".join(model_parts)

# ----------------------------
# DISPLAY RESULTS
# ----------------------------
st.header(f"📊 Results: {model_name}")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Optimal Order Qty", f"{Q_optimal:.0f} units")

with col2:
    st.metric("Order Every", f"{T_optimal * 365.0:.1f} days")

with col3:
    st.metric("Annual Inventory Cost", f"₹{cost_final:.2f}")
    st.caption("Ordering + holding (+ backorder structure if enabled). Purchase cost shown below.")

with col4:
    if has_backorders:
        st.metric("Backorder Metric", f"{x_eoqb * 100:.2f}%")
    else:
        st.metric("Reorder Point", f"{reorder_point:.0f} units")

col5, col6, col7, col8 = st.columns(4)

with col5:
    st.metric("Defect Rate", f"{defect_rate * 100:.4f}%")

with col6:
    if is_perishability_constrained:
        st.metric("Max Before Spoil", f"{max_before_spoil:.0f} units")
    else:
        st.metric("Shelf Life", f"{shelf_life_days} days")

with col7:
    st.metric("Yield Rate", f"{gamma * 100:.4f}%")

with col8:
    if has_backorders:
        savings_vs_eoq = max(cost_eoq - cost_final, 0.0)
        st.metric("Savings vs Classic EOQ", f"₹{savings_vs_eoq:.2f}")

# ----------------------------
# DETAILED INSIGHTS
# ----------------------------
st.subheader("💡 Active Features")

features_active = []
if has_backorders:
    features_active.append(f"✅ **Backorders:** Enabled (penalty = ₹{backorder_penalty:.4f}/unit/year)")
if has_defects:
    features_active.append(
        f"✅ **Defects:** {defect_rate * 100:.4f}% defective → order more to achieve usable stock"
    )
if is_perishability_constrained:
    features_active.append(
        f"✅ **Perishability:** {shelf_life_days}-day shelf life caps Q at {max_before_spoil:.0f}"
    )

if len(features_active) == 0:
    st.info("ℹ️ Using **Classic EOQ** - no special constraints active")
else:
    for feature in features_active:
        st.markdown(feature)

# ----------------------------
# COMPARISON TABLE
# ----------------------------
st.subheader("⚖️ Model Comparison")

comparison_data = {
    "Model": ["Classic EOQ", "Current Model"],
    "Order Qty": [f"{Q_eoq:.0f} units", f"{Q_optimal:.0f} units"],
    "Frequency": [f"{T_eoq * 365.0:.1f} days", f"{T_optimal * 365.0:.1f} days"],
    "Inventory Cost": [f"₹{cost_eoq:.2f}", f"₹{cost_final:.2f}"],
    "Features": ["None", model_name.replace("EOQ with ", "")]
}
comp_df = pd.DataFrame(comparison_data)
st.dataframe(comp_df, use_container_width=True, hide_index=True)

# ----------------------------
# COST BREAKDOWN (includes purchase)
# ----------------------------
st.subheader("💰 Cost Breakdown")

fixed_ann = (annual_demand / Q_optimal) * fixed_cost
holding_ann = (Q_optimal / 2.0) * holding_cost_true  # show true holding cost (not EPS)
purchase_ann = annual_demand * unit_cost

components = ["Fixed Ordering", "Holding", "Purchase"]
values = [fixed_ann, holding_ann, purchase_ann]

if has_backorders:
    # Same structure as your original (kept), shown as an added line item
    backorder_ann = (Q_optimal * (x_eoqb ** 2) / 2.0) * backorder_penalty
    components.insert(2, "Backorder")
    values.insert(2, backorder_ann)

total_ann = sum(values)

breakdown_df = pd.DataFrame({
    "Component": components + ["TOTAL"],
    "Annual Cost (₹)": [f"{v:.2f}" for v in values] + [f"{total_ann:.2f}"]
})
st.dataframe(breakdown_df, use_container_width=True, hide_index=True)

# ----------------------------
# VISUALIZATION (classic trade-off curve)
# ----------------------------
st.subheader("📈 Cost Trade-off Curve (Ordering + Holding)")

Q_range = np.linspace(max(Q_optimal * 0.3, 10.0), max(Q_optimal * 2.5, 20.0), 100)
fixed_costs = (annual_demand / Q_range) * fixed_cost
holding_costs = (Q_range / 2.0) * holding_cost_true  # use true holding cost for plot clarity
total_costs = fixed_costs + holding_costs

fig, ax = plt.subplots(figsize=(10, 5))
ax.plot(Q_range, fixed_costs, "r--", label="Fixed Cost", linewidth=2)
ax.plot(Q_range, holding_costs, "b--", label="Holding Cost", linewidth=2)
ax.plot(Q_range, total_costs, "g-", label="Total Cost", linewidth=3)

# Plot optimal point on the ordering+holding curve:
opt_total = (annual_demand / Q_optimal) * fixed_cost + (Q_optimal / 2.0) * holding_cost_true
ax.plot(Q_optimal, opt_total, "go", markersize=10, label=f"Chosen Q={Q_optimal:.0f}")

if is_perishability_constrained:
    ax.axvline(x=max_before_spoil, color="orange", linestyle=":", linewidth=2, label="Spoilage limit")

ax.set_xlabel("Order Quantity (Q)", fontsize=11, fontweight="bold")
ax.set_ylabel("Annual Cost (₹)", fontsize=11, fontweight="bold")
ax.set_title(f"{model_name} Cost Analysis", fontsize=13, fontweight="bold")
ax.legend()
ax.grid(True, alpha=0.3)
st.pyplot(fig)

# FOOTER
st.markdown("---")
st.markdown("""
**Built with Streamlit | Based on ISyE 645 Inventory Models**  
Toggles control whether backorders, defects, and perishability are applied.
""")



