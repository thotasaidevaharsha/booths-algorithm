import streamlit as st
import pandas as pd

# ------------------------------------------------------------
# Two's complement helpers
# ------------------------------------------------------------
def mask_bits(n: int) -> int:
    return (1 << n) - 1

def to_twos(val: int, n: int) -> str:
    """Convert signed int -> n-bit two's complement binary string."""
    if val < 0:
        val = (1 << n) + val
    return format(val & mask_bits(n), f"0{n}b")

def raw_to_signed(raw: int, n: int) -> int:
    """Convert raw n-bit int (0..2^n-1) -> signed int using two's complement."""
    sign_bit = 1 << (n - 1)
    if raw & sign_bit:
        return raw - (1 << n)
    return raw

def signed_to_raw(val: int, n: int) -> int:
    """Convert signed int -> raw n-bit int."""
    return val & mask_bits(n)

# ------------------------------------------------------------
# Correct Booth's Algorithm with detailed trace
# ------------------------------------------------------------
def booth_trace(multiplicand: int, multiplier: int, n_bits: int | None = None):
    """
    Simulate Booth's algorithm for signed integers.

    Returns:
      steps: list of dicts, each with:
         Step, Operation, A (Accumulator), Q (Multiplier), Q₋₁, SC, Description
      product_signed: final integer result
      product_bin: 2n-bit binary string
      n: bits per register
    """
    # AUTO bit-width
    if n_bits is None:
        n_bits = max(multiplicand.bit_length(), multiplier.bit_length()) + 1
        if n_bits < 2:
            n_bits = 2

    n = n_bits
    mask = mask_bits(n)

    # Initial raw register values
    M_raw = signed_to_raw(multiplicand, n)   # Multiplicand
    Q_raw = signed_to_raw(multiplier, n)     # Multiplier
    A_raw = 0                                # Accumulator
    Q_minus1 = 0                             # Q(-1)
    SC = n                                   # Step counter

    # Precompute +M and -M in raw form
    M_pos_raw = M_raw
    M_neg_raw = signed_to_raw(-multiplicand, n)

    steps = []

    def make_row(step_no, op, desc, A_raw_val, Q_raw_val, Qm1_val, SC_val):
        return {
            "Step": step_no,
            "Operation": op,
            "A (Accumulator)": to_twos(raw_to_signed(A_raw_val, n), n),
            "Q (Multiplier)": to_twos(raw_to_signed(Q_raw_val, n), n),
            "Q₋₁": Qm1_val,
            "SC": SC_val,
            "Description": desc
        }

    # Step 0: INITIAL
    steps.append(
        make_row(
            0,
            "INITIAL",
            f"Initialize: A=0, Q=Multiplier ({multiplier}), Q₋₁=0, SC={SC}",
            A_raw, Q_raw, Q_minus1, SC
        )
    )

    step_counter = 0

    for i in range(n):
        q0 = Q_raw & 1
        pair = (q0, Q_minus1)

        # ---------- Stage 1: Arithmetic operation ----------
        if pair == (0, 1):
            A_raw = (A_raw + M_pos_raw) & mask
            op = "ADD"
            desc = "Q₀Q₋₁ = 01 → A = A + M"
        elif pair == (1, 0):
            A_raw = (A_raw + M_neg_raw) & mask
            op = "SUBTRACT"
            desc = "Q₀Q₋₁ = 10 → A = A - M"
        else:
            op = "NOP"
            desc = f"Q₀Q₋₁ = {q0}{Q_minus1} → No arithmetic operation"

        step_counter += 1
        steps.append(make_row(step_counter, op, desc, A_raw, Q_raw, Q_minus1, SC))

        # ---------- Stage 2: Arithmetic Right Shift on (A, Q, Q-1) ----------
        combined = (A_raw << (n + 1)) | (Q_raw << 1) | Q_minus1
        sign_bit_position = 2 * n
        sign_mask = 1 << sign_bit_position

        # arithmetic right shift on 2n+1 bits
        if combined & sign_mask:
            combined = (combined >> 1) | sign_mask
        else:
            combined = combined >> 1

        A_raw = (combined >> (n + 1)) & mask
        Q_raw = (combined >> 1) & mask
        Q_minus1 = combined & 1

        SC -= 1

        step_counter += 1
        steps.append(
            make_row(
                step_counter,
                "SHIFT",
                "Arithmetic right shift of (A, Q, Q₋₁)",
                A_raw, Q_raw, Q_minus1, SC
            )
        )

    # Final product
    product_raw = (A_raw << n) | Q_raw
    sign_bit_2n = 1 << (2 * n - 1)
    if product_raw & sign_bit_2n:
        product_signed = product_raw - (1 << (2 * n))
    else:
        product_signed = product_raw

    product_bin = format(product_raw & ((1 << (2 * n)) - 1), f"0{2*n}b")
    return steps, product_signed, product_bin, n

# ------------------------------------------------------------
# UI THEME — Light, colorful, “project-heavy” feel
# ------------------------------------------------------------
st.set_page_config(page_title="Booth's Algorithm Simulator", layout="wide")

st.markdown("""
<style>
body, .stApp {
    background: linear-gradient(135deg, #e0f2fe 0%, #fef3c7 100%);
    color: #0f172a;
    font-family: "Segoe UI", sans-serif;
}
.header-title {
    font-size: 2.3rem;
    font-weight: 800;
    color: #1d4ed8;
}
.header-sub {
    color: #475569;
    font-size: 0.95rem;
    margin-bottom: 1rem;
}
.panel {
    background: #ffffff;
    padding: 1.1rem 1.3rem;
    border-radius: 14px;
    border: 1px solid rgba(148,163,184,0.4);
    box-shadow: 0 10px 30px rgba(15,23,42,0.12);
    margin-bottom: 1rem;
}
.step-card {
    background: #f9fafb;
    border-radius: 10px;
    border-left: 6px solid #6366f1;
    padding: 9px 12px;
    margin-bottom: 8px;
    font-family: "JetBrains Mono", monospace;
    font-size: 0.9rem;
}
.step-op-ADD { border-left-color: #16a34a; background: #ecfdf5; }
.step-op-SUBTRACT { border-left-color: #dc2626; background: #fef2f2; }
.step-op-SHIFT { border-left-color: #2563eb; background: #eff6ff; }
.step-op-NOP { border-left-color: #6b7280; background: #f4f4f5; }
.final-box {
    background: linear-gradient(135deg, #22c55e 0%, #a5b4fc 60%, #f97316 100%);
    border-radius: 16px;
    padding: 1rem 1.3rem;
    margin-top: 0.8rem;
    color: #0f172a;
    box-shadow: 0 12px 35px rgba(15,23,42,0.25);
}
.final-main {
    font-size: 1.2rem;
    font-weight: 800;
}
.final-bin {
    font-family: "JetBrains Mono", monospace;
    margin-top: 4px;
}
.small-caption {
    color: #0f172a;
    font-size: 0.78rem;
    opacity: 0.9;
}
.tag-pill {
    display:inline-block;
    padding:2px 8px;
    border-radius:999px;
    background:#e5e7eb;
    font-size:0.75rem;
    margin-right:4px;
}
</style>
""", unsafe_allow_html=True)

# ------------------------------------------------------------
# HEADER
# ------------------------------------------------------------
st.markdown("<div class='header-title'>Booth’s Multiplication Algorithm Simulator</div>", unsafe_allow_html=True)
st.markdown("<div class='header-sub'>Signed binary multiplication using Booth’s algorithm with full register-level visualization (A, Q, Q₋₁, SC).</div>", unsafe_allow_html=True)

# ------------------------------------------------------------
# INPUT PANEL
# ------------------------------------------------------------
with st.container():
    st.markdown("<div class='panel'>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1, 1, 1])
    with c1:
        multiplicand = st.number_input("A (Multiplicand)", value=3, step=1, format="%d")
    with c2:
        multiplier = st.number_input("Q (Multiplier)", value=3, step=1, format="%d")
    with c3:
        example = st.selectbox(
            "Quick Examples",
            ["Custom", "3 × 3", "5 × -3", "-7 × 3", "-4 × -6"]
        )
        if example != "Custom":
            if example == "3 × 3":
                multiplicand, multiplier = 3, 3
            elif example == "5 × -3":
                multiplicand, multiplier = 5, -3
            elif example == "-7 × 3":
                multiplicand, multiplier = -7, 3
            elif example == "-4 × -6":
                multiplicand, multiplier = -4, -6

    auto_bits = st.checkbox("Auto bit-width (recommended)", value=True)
    if auto_bits:
        n_bits = None
        st.caption("Bit-width = min bits to represent both inputs in 2's complement, plus 1 extra sign bit.")
    else:
        n_bits = st.slider("Manual register width (n bits)", min_value=2, max_value=16, value=5)

    run = st.button("Run Booth's Algorithm 🚀", use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)

# ------------------------------------------------------------
# MAIN EXECUTION
# ------------------------------------------------------------
if run:
    steps, product_signed, product_bin, n = booth_trace(multiplicand, multiplier, n_bits)
    python_product = multiplicand * multiplier
    match = (product_signed == python_product)

    # Final result card
    st.markdown(f"""
    <div class='final-box'>
        <div class='final-main'>
            Result: {multiplicand} × {multiplier} = {product_signed}
        </div>
        <div class='final-bin'>
            Product (A‖Q) in binary (2n = {2*n} bits): <b>{product_bin}</b>
        </div>
        <div class='small-caption'>
            Python check: {multiplicand} × {multiplier} = {python_product} → 
            <span style="font-weight:700;">{"MATCH ✅" if match else "MISMATCH ❌"}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Smart analysis
    st.markdown("### 🔎 Smart Analysis")
    colA, colB, colC, colD = st.columns(4)
    num_add = sum(1 for s in steps if s["Operation"] == "ADD")
    num_sub = sum(1 for s in steps if s["Operation"] == "SUBTRACT")
    num_shift = sum(1 for s in steps if s["Operation"] == "SHIFT")
    num_nop = sum(1 for s in steps if s["Operation"] == "NOP")

    with colA:
        st.metric("ADD operations", num_add)
    with colB:
        st.metric("SUBTRACT operations", num_sub)
    with colC:
        st.metric("SHIFT operations", num_shift)
    with colD:
        st.metric("NOP operations", num_nop)

    st.caption("These counts show how Booth’s algorithm reduces additions/subtractions by grouping bits (00, 01, 10, 11).")

    # Step explorer (focus on one step)
    st.markdown("### 🧭 Step Explorer")
    step_numbers = [s["Step"] for s in steps]
    focus_step = st.selectbox("Select step to inspect:", step_numbers, index=min(1, len(step_numbers)-1))

    focus = next(s for s in steps if s["Step"] == focus_step)
    st.markdown(f"""
    <div class='panel'>
    <span class='tag-pill'>Focused Step: {focus['Step']}</span>
    <span class='tag-pill'>{focus['Operation']}</span>
    <br><br>
    A (Accumulator) = <code>{focus['A (Accumulator)']}</code><br>
    Q (Multiplier) = <code>{focus['Q (Multiplier)']}</code><br>
    Q₋₁ = <code>{focus['Q₋₁']}</code><br>
    SC = <code>{focus['SC']}</code><br><br>
    <span class='small-caption'>{focus['Description']}</span>
    </div>
    """, unsafe_allow_html=True)

    # Step-by-step cards
    st.markdown("### 📜 Full Step-by-Step Execution")
    st.write("Detailed trace of Booth's algorithm with every register state:")

    for row in steps:
        op = row["Operation"]
        css_class = "step-card"
        if op == "ADD":
            css_class += " step-op-ADD"
        elif op == "SUBTRACT":
            css_class += " step-op-SUBTRACT"
        elif op == "SHIFT":
            css_class += " step-op-SHIFT"
        elif op == "NOP":
            css_class += " step-op-NOP"
        # INITIAL keeps default style

        st.markdown(f"""
        <div class="{css_class}">
            <b>Step {row['Step']}</b> • {row['Operation']}<br>
            A = <code>{row['A (Accumulator)']}</code> &nbsp;&nbsp;
            Q = <code>{row['Q (Multiplier)']}</code> &nbsp;&nbsp;
            Q₋₁ = <code>{row['Q₋₁']}</code> &nbsp;&nbsp;
            SC = <code>{row['SC']}</code><br>
            <span class="small-caption">{row['Description']}</span>
        </div>
        """, unsafe_allow_html=True)

    # Table view
    st.markdown("### 📊 Step Table (like textbook format)")
    df = pd.DataFrame(steps)
    st.table(df)

    # Reference box
    with st.expander("📘 Booth’s Algorithm Rule Reference"):
        st.markdown("""
        - Registers used: **A (Accumulator)**, **Q (Multiplier)**, **Q₋₁**, **M (Multiplicand)**, **SC (Step Counter)**  
        - For each iteration:
          - Check pair (Q₀, Q₋₁):  
            - `01` → **ADD**: A = A + M  
            - `10` → **SUBTRACT**: A = A − M  
            - `00` or `11` → **NOP** (no arithmetic)  
          - Then perform **arithmetic right shift** on (A, Q, Q₋₁)  
          - Decrement SC  
        - After SC reaches 0, final product is (A‖Q).
        """)

else:
    st.info("Enter A and Q, choose bit-width (or use Auto), then click **Run Booth's Algorithm 🚀** to see the full visual simulation.")
