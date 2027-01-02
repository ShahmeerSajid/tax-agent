"""
This file adds Ontario's three extra pieces of provincial tax, which no other
province has today. The surtax is an extra tax on the basic Ontario tax (the
Ontario tax after non-refundable credits): 20% of the part above a first
threshold, plus 36% of the part above a second threshold. The Ontario tax
reduction lowers tax for people with small Ontario tax amounts and disappears
as tax grows. The Ontario Health Premium is a separate charge, from $0 up to
$900, based on taxable income. The rules are the CRA's T4127 payroll formulas
V1 (surtax), S (tax reduction) and V2 (Health Premium), stored with their
source page in data/tax_parameters_2026.json under "ontario".

We need this because Ontario answers were too low without them: anyone with
taxable income above $20,000 pays the Health Premium, and higher earners pay
the surtax. None of these is optional; they are part of every Ontario return.
The functions only take numbers that credits.py has already worked out, so the
order matches the Ontario return: basic Ontario tax, plus surtax, minus tax
reduction, plus Health Premium. The tax reduction is applied without
dependants, which the results say.
"""

REDUCTION_NOTE = "The Ontario tax reduction is applied without dependants."


# Returns the Ontario surtax on a basic Ontario tax amount (after credits):
# 20% of the tax above the first threshold, plus 36% of the tax above the
# second threshold.
def ontario_surtax(basic_ontario_tax, surtax):
    extra = 0.0
    if basic_ontario_tax > surtax["first_threshold"]:
        extra += surtax["first_rate"] * (basic_ontario_tax - surtax["first_threshold"])
    if basic_ontario_tax > surtax["second_threshold"]:
        extra += surtax["second_rate"] * (basic_ontario_tax - surtax["second_threshold"])
    return round(extra, 2)


# Returns the Ontario tax reduction (without dependants): twice the basic
# amount minus the tax so far, never more than the tax itself and never
# below zero. It only matters for small Ontario tax amounts.
def ontario_tax_reduction(tax_before_reduction, reduction):
    allowed = 2 * reduction["basic_amount"] - tax_before_reduction
    return round(max(min(tax_before_reduction, allowed), 0.0), 2)


# Returns the Ontario Health Premium for a taxable income by finding the band
# the income falls in: the band's base amount plus its rate times the income
# above the band's start, capped at the band's maximum.
def ontario_health_premium(taxable_income, bands):
    for band in bands:
        upper = band["up_to"]
        if taxable_income > band["over"] and (upper is None or taxable_income <= upper):
            amount = band["base"] + band["rate"] * (taxable_income - band["over"])
            return round(float(min(amount, band["cap"])), 2)
    return 0.0


# Applies all three Ontario pieces in the order of the Ontario return and
# returns each piece plus the final Ontario tax (including the Health Premium).
def ontario_additions(basic_ontario_tax, taxable_income, ontario):
    surtax = ontario_surtax(basic_ontario_tax, ontario["surtax"])
    reduction = ontario_tax_reduction(basic_ontario_tax + surtax, ontario["tax_reduction"])
    premium = ontario_health_premium(taxable_income, ontario["health_premium"])
    ontario_tax = round(basic_ontario_tax + surtax - reduction + premium, 2)
    return {
        "basic_ontario_tax": basic_ontario_tax,
        "surtax": surtax,
        "tax_reduction": reduction,
        "health_premium": premium,
        "ontario_tax": ontario_tax,
    }


# Works out the Ontario Health Premium on its own, for the
# calculate_ontario_health_premium tool: it reads the stored bands for the tax
# year, finds the band and returns the premium with the band that was used,
# so the AI never has to do this arithmetic itself.
def health_premium_result(taxable_income, tax_year=None):
    from backend.common import get_parameters

    if not isinstance(taxable_income, (int, float)) or taxable_income < 0:
        raise ValueError("taxable_income must be a number of at least 0")
    params = get_parameters(tax_year)
    ontario = params["ontario"]
    bands = ontario["health_premium"]
    premium = ontario_health_premium(taxable_income, bands)
    band = next(
        (b for b in bands if taxable_income > b["over"] and (b["up_to"] is None or taxable_income <= b["up_to"])),
        None,
    )
    return {
        "result_type": "calculation",
        "tax_year": params["tax_year"],
        "province": "ON",
        "taxable_income": float(taxable_income),
        "health_premium": premium,
        "band_used": band,
        "notes": [
            "The Health Premium is based on taxable income. No premium is charged on taxable income of $20,000 or less.",
        ],
        "sources": ontario["source_urls"],
    }
