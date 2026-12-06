def monthly_emi(principal, annual_rate, years):
    """Return the monthly EMI for a loan."""
    r = annual_rate / 12 / 100        # monthly interest rate
    n = years * 12                    # total number of monthly payments
    if r == 0:
        return principal / n
    return principal * r * (1 + r) ** n / ((1 + r) ** n - 1)


def total_interest(principal, annual_rate, years):
    """Return the total interest paid over the whole loan."""
    emi = monthly_emi(principal, annual_rate, years)
    return emi * years * 12 - principal