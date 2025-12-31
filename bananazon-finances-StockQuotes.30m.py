#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/swiftbar-plugins/blob/main/bananazon-finance-StockQuotes.30m.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>Show info about the specified stock symbols</xbar.desc>
# <xbar.title>Stock Quotes</xbar.title>
# <xbar.var>boolean(DEBUG_ENABLED=false): Show debugging menu</xbar.var>
# <xbar.var>boolean(EXTENDED_DETAILS_ENABLED=true): Show extended information about the specified mountpoint</xbar.var>
# <xbar.var>string(SYMBOLS=["GOOG", "AAPL"]): An array of stock symbols</xbar.var>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[DEBUG_ENABLED=false, EXTENDED_DETAILS_ENABLED=true, SYMBOLS=["GOOG", "AAPL"]</swiftbar.environment>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>
# <swiftbar.refreshInterval>600</swiftbar.refreshInterval>

import re
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Tuple, cast

from dacite import Config, from_dict
from yahooquery import Ticker

from swiftbar import glyphs
from swiftbar.data import stock_quotes
from swiftbar.params import Params
from swiftbar.plugin import Plugin, PluginOption, PluginSettingConfig
from swiftbar.util import conversion, time

plugin = Plugin(debug=False, disable_brew=False)

DEFAULT_SYMBOLS = ["GOOG", "AAPL"]


class StockQuotes:
    def __init__(self, **kwargs) -> None:
        self.success: bool = True
        self.error: str | None = None

        self.symbols = kwargs.get("symbols", [])
        self.extended_details_enabled = kwargs.get("extended_details_enabled", False)
        self.data: list[stock_quotes.QuoteData] = []
        self.updated: str | None = None

    # def _parse_yahoo_datetime(self, s: str) -> datetime:
    #     # Replace placeholder :S with :00
    #     if s.endswith(':S'):
    #             s = s.replace(':S', ':00')
    #     return datetime.fromisoformat(s)

    def _validate_symbols(self):
        pass

    def _sanitize_phone_number(self, phone_number: str) -> str:
        parts = re.findall(r"(\d+)", phone_number)
        if parts and len(parts) == 3:
            return "-".join(parts)
        return phone_number

    def _get_change_info(self, current: float, previous: float) -> Tuple[str, str, str]:
        amount = current - previous
        percent = (current - previous) / previous * 100

        if amount == 0:
            symbol = ""
            change_color = ""
        elif amount > 0:
            symbol = "+"
            change_color = "green"
        elif amount < 0:
            symbol = "-"
            change_color = "red"

        symbol = "+" if amount > 0 else "-"

        change_amt = f"{symbol}{conversion.pad_float(abs(amount))}"
        change_pct = f"{symbol}{conversion.pad_float(abs(percent))}%"

        return change_amt, change_pct, change_color

    def to_currency(self, number: int | float = 0.0, symbol: str = "$") -> str:
        """
        Convert the specified integer as a dollar based format, e.g., $2,000.
        """
        return f"{symbol}{self.numerize(number=number, as_int=False)}"

    def numerize(self, number: float | int = 0, *, as_int: bool = False) -> str:
        abs_number = abs(number)
        sign = "-" if number < 0 else ""

        # Under 1M → actual number
        if abs_number < 1_000_000:
            if as_int:
                return f"{int(number):,}"
            return f"{number:,.2f}"

        # 1M and up → numerized
        if abs_number >= 1_000_000_000_000:
            value, suffix = abs_number / 1_000_000_000_000, "T"
        elif abs_number >= 1_000_000_000:
            value, suffix = abs_number / 1_000_000_000, "B"
        else:
            value, suffix = abs_number / 1_000_000, "M"

        if as_int:
            return f"{sign}{int(value)}{suffix}"

        return f"{sign}{value:.2f}{suffix}"

    def get_quotes(self):
        quotes_map: dict[str, stock_quotes.QuoteData] = {}

        for symbol in self.symbols:
            quotes_map[symbol] = stock_quotes.QuoteData(symbol=symbol)

        try:
            self.ticker = Ticker(self.symbols)
        except Exception as e:
            self.success = False
            self.error = str(e)
            return

        plugin.logger.info("refreshing data")
        quotes_dict = cast(dict[str, dict], self.ticker.all_modules)
        for symbol, data in quotes_dict.items():
            # Preprocess some stuff that dataclass doesn't like
            try:
                if "52WeekChange" in data["defaultKeyStatistics"]:
                    data["defaultKeyStatistics"]["fiftyTwoWeekChange"] = data[
                        "defaultKeyStatistics"
                    ]["52WeekChange"]
                    del data["defaultKeyStatistics"]["52WeekChange"]
            except Exception:
                pass

            for idx, trend_item in enumerate(data["earningsTrend"]["trend"]):
                if "epsTrend" in data["earningsTrend"]["trend"][idx]:
                    old_eps_trend = data["earningsTrend"]["trend"][idx]["epsTrend"]
                    try:
                        data["earningsTrend"]["trend"][idx]["epsTrend"] = {
                            "thirtyDaysAgo": old_eps_trend["30daysAgo"],
                            "sixtyDaysAgo": old_eps_trend["60daysAgo"],
                            "sevenDaysAgo": old_eps_trend["7daysAgo"],
                            "ninetyDaysAgo": old_eps_trend["90daysAgo"],
                            "current": old_eps_trend["current"],
                            "epsTrendCurrency": old_eps_trend["epsTrendCurrency"],
                        }
                    except Exception:
                        pass

            all_modules = from_dict(
                data_class=stock_quotes.AllModules,
                data=data,
                config=Config(type_hooks={datetime: datetime.fromisoformat}),
            )
            if all_modules.assetProfile.phone:
                all_modules.assetProfile.phone = self._sanitize_phone_number(
                    phone_number=all_modules.assetProfile.phone
                )

            quotes_map[symbol] = stock_quotes.QuoteData(
                symbol=symbol,
                currency_symbol=all_modules.price.currencySymbol
                if all_modules.price.currencySymbol
                else "$",
                assetProfile=all_modules.assetProfile,
                balanceSheetHistory=all_modules.balanceSheetHistory,
                balanceSheetHistoryQuarterly=all_modules.balanceSheetHistoryQuarterly,
                calendarEvents=all_modules.calendarEvents,
                cashflowStatementHistory=all_modules.cashflowStatementHistory,
                cashFlowStatementHistoryQuarterly=all_modules.cashFlowStatementHistoryQuarterly,
                defaultKeyStatistics=all_modules.defaultKeyStatistics,
                earnings=all_modules.earnings,
                earningsHistory=all_modules.earningsHistory,
                earningsTrend=all_modules.earningsTrend,
                financialData=all_modules.financialData,
                fundOwnership=all_modules.fundOwnership,
                indexTrend=all_modules.indexTrend,
                industryTrend=all_modules.industryTrend,
                insiderHolders=all_modules.insiderHolders,
                insiderTransactions=all_modules.insiderTransactions,
                institutionOwnership=all_modules.institutionOwnership,
                majorHoldersBreakdown=all_modules.majorHoldersBreakdown,
                netSharePurchaseActivity=all_modules.netSharePurchaseActivity,
                pageViews=all_modules.pageViews,
                quoteType=all_modules.quoteType,
                price=all_modules.price,
                recommendationTrend=all_modules.recommendationTrend,
                secFilings=all_modules.secFilings,
                summaryDetail=all_modules.summaryDetail,
                summaryProfile=all_modules.summaryProfile,
                upgradeDowngradeHistory=all_modules.upgradeDowngradeHistory,
            )

            quotes_dict = cast(dict[str, dict], self.ticker.quotes)
            if quotes_map[symbol]:
                for symbol, item in quotes_dict.items():
                    quotes = from_dict(
                        data_class=stock_quotes.Quotes,
                        data=cast(dict, item),
                        config=Config(type_hooks={datetime: datetime.fromisoformat}),
                    )
                    quotes_map[symbol].quotes = quotes

            for symbol, item in self.ticker.technical_insights.items():
                if quotes_map[symbol]:
                    technical_insights = from_dict(
                        data_class=stock_quotes.TechnicalInsights,
                        data=cast(dict, item),
                        config=Config(type_hooks={datetime: datetime.fromisoformat}),
                    )
                    quotes_map[symbol].technicalInsights = technical_insights

        for symbol, data in quotes_map.items():
            if (
                data.financialData.currentPrice
                and data.price.regularMarketPreviousClose
            ):
                change_amt, change_pct, change_color = self._get_change_info(
                    current=data.financialData.currentPrice,
                    previous=data.price.regularMarketPreviousClose,
                )

                quotes_map[symbol].current = data.financialData.currentPrice
                quotes_map[symbol].previous = data.price.regularMarketPreviousClose
                quotes_map[symbol].change = change_amt
                quotes_map[symbol].change_pct = change_pct
                quotes_map[symbol].change_color = change_color
            # else:
            #     del quotes_map[symbol]

        if len(quotes_map) <= 0:
            self.success = False
            self.error = "No quote data found"
            return

        if len(quotes_map.keys()) < len(self.symbols):
            missing = list(set(self.symbols).difference(quotes_map.keys()))
            plugin.logger.error(
                f"the following symbols were not found in the results set: {','.join(missing)}"
            )

        plugin.logger.info("refresh complete")
        self.updated = time.get_human_timestamp()

        for _, quote in quotes_map.items():
            self.data.append(quote)


def main() -> None:
    global plugin

    valid_symbols: list[str] = []

    # Special handling here
    if (
        "OPTIONS" in plugin.configuration
        and type(plugin.configuration["SYMBOLS"]) is list
        and len(plugin.configuration["SYMBOLS"]) > 0
    ):
        valid_symbols = plugin.configuration["SYMBOLS"]
    else:
        valid_symbols = DEFAULT_SYMBOLS

    plugin.defaults = OrderedDict(
        [
            (
                "SYMBOLS",
                PluginOption(
                    default_value=valid_symbols,
                    type=str,
                ),
            ),
            (
                "EXTENDED_DETAILS_ENABLED",
                PluginOption(
                    default_value=True,
                    valid_values=[True, False],
                    type=bool,
                    setting_configuration=PluginSettingConfig(
                        default=False,
                        flag="--extended-details",
                        title="extended quote details",
                    ),
                ),
            ),
        ]
    )

    plugin.setup()

    extended_details_enabled = plugin.configuration["EXTENDED_DETAILS_ENABLED"]
    symbols = plugin.configuration["SYMBOLS"]

    quotes = StockQuotes(
        symbols=symbols, extended_details_enabled=extended_details_enabled
    )
    quotes.get_quotes()

    if quotes.success and len(quotes.data) > 0:
        longest_symbol: int = 0
        for q in quotes.data:
            longest_symbol = (
                len(q.symbol) if len(q.symbol) > longest_symbol else longest_symbol
            )

        plugin.print_menu_title(
            text=f"{glyphs.cod_graph_line}{glyphs.icon_spacer}Stocks"
        )

        if extended_details_enabled:
            for q in quotes.data:
                company_info: OrderedDict = OrderedDict()
                if q.price.longName:
                    company_info["Company"] = q.price.longName
                if q.assetProfile.website:
                    company_info["Web Site"] = q.assetProfile.website
                # if q.assetProfile.irWebsite:
                #     company_info["Investor Relations Web Site"] = (
                #         q.assetProfile.irWebsite
                #     )
                if (
                    q.summaryProfile.address1
                    and q.summaryProfile.city
                    and q.summaryProfile.state
                    and q.summaryProfile.zip
                ):
                    company_info["Location"] = (
                        f"{q.summaryProfile.address1}, {q.summaryProfile.city}, {q.summaryProfile.state}, {q.summaryProfile.zip}"
                    )
                if q.assetProfile.phone:
                    company_info["Phone"] = q.assetProfile.phone
                if q.assetProfile.fullTimeEmployees:
                    company_info["FT Employees"] = quotes.numerize(
                        number=q.assetProfile.fullTimeEmployees, as_int=True
                    )
                if q.price.exchangeName:
                    company_info["Exchange"] = q.price.exchangeName

                if q.assetProfile.companyOfficers:
                    company_officers: dict[str, OrderedDict] = {}
                    for officer in q.assetProfile.companyOfficers:
                        if officer.name:
                            company_officers[officer.name] = OrderedDict()
                            if officer.title:
                                company_officers[officer.name]["Title"] = officer.title
                            if officer.totalPay:
                                company_officers[officer.name]["Total Pay"] = (
                                    quotes.numerize(officer.totalPay)
                                )
                            if officer.yearBorn:
                                company_officers[officer.name]["Year Born"] = (
                                    officer.yearBorn
                                )
                            if officer.age:
                                company_officers[officer.name]["Age"] = officer.age

                if (
                    q.financialData
                    and q.defaultKeyStatistics
                    and q.price
                    and q.quotes
                    and q.summaryDetail
                ):
                    key_stats: OrderedDict = OrderedDict()
                    if q.summaryDetail.open:
                        key_stats["Open"] = quotes.to_currency(q.summaryDetail.open)
                    if q.summaryDetail.dayHigh:
                        key_stats["Day High"] = quotes.to_currency(
                            number=q.summaryDetail.dayHigh, symbol=q.currency_symbol
                        )
                    if q.summaryDetail.dayLow:
                        key_stats["Day Low"] = quotes.to_currency(
                            number=q.summaryDetail.dayLow, symbol=q.currency_symbol
                        )
                    if q.summaryDetail.previousClose:
                        key_stats["Previous Close"] = quotes.to_currency(
                            number=q.summaryDetail.previousClose,
                            symbol=q.currency_symbol,
                        )
                    if q.summaryDetail.averageVolume10days:
                        key_stats["10 Day Average Volume"] = quotes.numerize(
                            q.summaryDetail.averageVolume10days
                        )
                    # 52 Week
                    if (
                        q.summaryDetail.fiftyTwoWeekLow
                        and q.summaryDetail.fiftyTwoWeekHigh
                    ):
                        low = quotes.to_currency(
                            number=q.summaryDetail.fiftyTwoWeekLow,
                            symbol=q.currency_symbol,
                        )
                        high = quotes.to_currency(
                            number=q.summaryDetail.fiftyTwoWeekHigh,
                            symbol=q.currency_symbol,
                        )
                        key_stats["52 Week Range"] = f"{low} - {high}"
                    if q.summaryDetail.fiftyTwoWeekLow:
                        key_stats["52 Week Low"] = quotes.to_currency(
                            number=q.summaryDetail.fiftyTwoWeekLow,
                            symbol=q.currency_symbol,
                        )
                    if q.quotes.fiftyTwoWeekLowChange:
                        key_stats["52 Week Low Change"] = quotes.to_currency(
                            number=q.quotes.fiftyTwoWeekLowChange,
                            symbol=q.currency_symbol,
                        )
                    if q.quotes.fiftyTwoWeekLowChangePercent:
                        key_stats["52 Week Low Change %"] = conversion.float_to_pct(
                            number=q.quotes.fiftyTwoWeekLowChangePercent,
                        )
                    if q.summaryDetail.fiftyTwoWeekHigh:
                        key_stats["52 Week High"] = quotes.to_currency(
                            number=q.summaryDetail.fiftyTwoWeekHigh,
                            symbol=q.currency_symbol,
                        )
                    if q.quotes.fiftyTwoWeekHighChange:
                        key_stats["52 Week High Change"] = quotes.to_currency(
                            number=q.quotes.fiftyTwoWeekHighChange,
                            symbol=q.currency_symbol,
                        )
                    if q.quotes.fiftyTwoWeekHighChangePercent:
                        key_stats["52 Week High Change %"] = conversion.float_to_pct(
                            number=q.quotes.fiftyTwoWeekHighChangePercent,
                        )
                    if q.defaultKeyStatistics.fiftyTwoWeekChange:
                        key_stats["52 Week Change"] = quotes.to_currency(
                            number=q.defaultKeyStatistics.fiftyTwoWeekChange,
                            symbol=q.currency_symbol,
                        )
                    if q.quotes.fiftyTwoWeekChangePercent:
                        key_stats["52 Week Change %"] = conversion.float_to_pct(
                            q.quotes.fiftyTwoWeekChangePercent
                        )
                    # 50 Day
                    if q.quotes.fiftyDayAverage:
                        key_stats["50 Day Average"] = quotes.to_currency(
                            number=q.quotes.fiftyDayAverage,
                            symbol=q.currency_symbol,
                        )
                    if q.quotes.fiftyDayAverageChange:
                        key_stats["50 Day Average Change"] = quotes.to_currency(
                            number=q.quotes.fiftyDayAverageChange,
                            symbol=q.currency_symbol,
                        )
                    if q.quotes.fiftyDayAverageChangePercent:
                        key_stats["50 Day Average Change %"] = conversion.float_to_pct(
                            q.quotes.fiftyDayAverageChangePercent
                        )
                    # Targets
                    if q.financialData.targetHighPrice:
                        key_stats["Target High Price"] = quotes.to_currency(
                            number=q.financialData.targetHighPrice,
                            symbol=q.currency_symbol,
                        )
                    if q.financialData.targetLowPrice:
                        key_stats["Target Low Price"] = quotes.to_currency(
                            number=q.financialData.targetLowPrice,
                            symbol=q.currency_symbol,
                        )
                    if q.financialData.targetMeanPrice:
                        key_stats["Target Mean Price"] = quotes.to_currency(
                            number=q.financialData.targetMeanPrice,
                            symbol=q.currency_symbol,
                        )
                    if q.financialData.targetMedianPrice:
                        key_stats["Target Median Price"] = quotes.to_currency(
                            number=q.financialData.targetMedianPrice,
                            symbol=q.currency_symbol,
                        )
                    if q.defaultKeyStatistics.beta:
                        key_stats["Beta"] = quotes.numerize(
                            number=q.defaultKeyStatistics.beta,
                        )
                    if q.defaultKeyStatistics.sharesOutstanding:
                        key_stats["Shares Outstanding"] = quotes.numerize(
                            number=q.defaultKeyStatistics.sharesOutstanding
                        )
                    if q.defaultKeyStatistics.impliedSharesOutstanding:
                        key_stats["Implied Shares Outstanding"] = quotes.numerize(
                            number=q.defaultKeyStatistics.impliedSharesOutstanding
                        )
                    if q.defaultKeyStatistics.sharesShort:
                        key_stats["Shares Short"] = quotes.numerize(
                            number=q.defaultKeyStatistics.sharesShort
                        )
                    if q.defaultKeyStatistics.sharesShortPriorMonth:
                        key_stats["Shares Short Prior Month"] = quotes.numerize(
                            number=q.defaultKeyStatistics.sharesShortPriorMonth
                        )
                    if q.defaultKeyStatistics.sharesShortPreviousMonthDate:
                        key_stats["Shares Short Previous Month Date"] = (
                            q.defaultKeyStatistics.sharesShortPreviousMonthDate.strftime(
                                format="%Y-%m-%d"
                            )
                        )
                    if q.defaultKeyStatistics.floatShares:
                        key_stats["Public Float Shares"] = quotes.numerize(
                            number=q.defaultKeyStatistics.floatShares
                        )
                    if q.financialData.totalCash:
                        key_stats["Total Cash"] = quotes.to_currency(
                            number=q.financialData.totalCash,
                            symbol=q.currency_symbol,
                        )
                    if q.financialData.totalCashPerShare:
                        key_stats["Total Cash/Share"] = quotes.to_currency(
                            number=q.financialData.totalCashPerShare,
                            symbol=q.currency_symbol,
                        )
                    if q.financialData.totalDebt:
                        key_stats["Total Debt"] = quotes.to_currency(
                            number=q.financialData.totalDebt,
                            symbol=q.currency_symbol,
                        )
                    if q.financialData.totalRevenue:
                        key_stats["Total Revenue"] = quotes.to_currency(
                            number=q.financialData.totalRevenue,
                            symbol=q.currency_symbol,
                        )
                    if q.financialData.debtToEquity:
                        key_stats["Total Debt/Equity"] = conversion.float_to_pct(
                            number=q.financialData.debtToEquity
                        )
                    if q.financialData.recommendationKey:
                        key_stats["Recommendation"] = (
                            q.financialData.recommendationKey.replace("_", " ").title()
                        )

                if q.defaultKeyStatistics and q.summaryDetail:
                    dividend_information: OrderedDict = OrderedDict()
                    if q.summaryDetail.dividendRate and q.quotes.dividendYield:
                        dividend_information["Forward Dividend and Yield"] = (
                            f"{conversion.pad_float(number=q.summaryDetail.dividendRate)} ({conversion.float_to_pct(number=q.quotes.dividendYield)})"
                        )
                    if q.defaultKeyStatistics.lastDividendDate:
                        dividend_information["Last Dividend Date"] = (
                            datetime.fromtimestamp(
                                timestamp=q.defaultKeyStatistics.lastDividendDate,
                                tz=timezone.utc,
                            ).strftime(format="%Y-%m-%d")
                        )
                    if q.summaryDetail.payoutRatio:
                        dividend_information["Payout Ratio"] = conversion.float_to_pct(
                            number=q.summaryDetail.payoutRatio * 100
                        )
                    # if q.defaultKeyStatistics.lastDividendValue:
                    #     dividend_information["Last Dividend Value"] = quotes.to_currency(
                    #         number=q.defaultKeyStatistics.lastDividendValue,
                    #         symbol=q.currency_symbol,
                    #     )

                if q.defaultKeyStatistics and q.price and q.quotes and q.summaryDetail:
                    valuation_measures: OrderedDict = OrderedDict()
                    if q.price.marketCap:
                        valuation_measures["Market Cap"] = quotes.to_currency(
                            number=q.price.marketCap,
                            symbol=q.currency_symbol,
                        )
                    if q.defaultKeyStatistics.enterpriseValue:
                        valuation_measures["Enterprise Value"] = quotes.to_currency(
                            number=q.defaultKeyStatistics.enterpriseValue,
                            symbol=q.currency_symbol,
                        )
                    if q.quotes.trailingPE:
                        valuation_measures["Trailing P/E"] = conversion.pad_float(
                            q.quotes.trailingPE
                        )
                    if q.defaultKeyStatistics.forwardPE:
                        valuation_measures["Forward P/E"] = conversion.pad_float(
                            q.defaultKeyStatistics.forwardPE
                        )
                    if q.summaryDetail.priceToSalesTrailing12Months:
                        valuation_measures["Price/Sales (ttm)"] = conversion.pad_float(
                            q.summaryDetail.priceToSalesTrailing12Months
                        )
                    if q.defaultKeyStatistics.priceToBook:
                        valuation_measures["Price/Book (mrq)"] = conversion.pad_float(
                            q.defaultKeyStatistics.priceToBook
                        )
                    if q.defaultKeyStatistics.enterpriseToRevenue:
                        valuation_measures["Enterprise Value/Revenue"] = (
                            conversion.pad_float(
                                q.defaultKeyStatistics.enterpriseToRevenue
                            )
                        )
                    if q.defaultKeyStatistics.enterpriseToEbitda:
                        valuation_measures["Enterprise Value/EBITDA"] = (
                            conversion.pad_float(
                                q.defaultKeyStatistics.enterpriseToEbitda
                            )
                        )
                if q.defaultKeyStatistics and q.quotes:
                    events: OrderedDict = OrderedDict()
                    if q.defaultKeyStatistics.lastFiscalYearEnd:
                        events["Last Fiscal Year End"] = (
                            q.defaultKeyStatistics.lastFiscalYearEnd.strftime(
                                format="%Y-%m-%d"
                            )
                        )
                    if q.defaultKeyStatistics.nextFiscalYearEnd:
                        events["Next Fiscal Year End"] = (
                            q.defaultKeyStatistics.nextFiscalYearEnd.strftime(
                                format="%Y-%m-%d"
                            )
                        )
                    if q.defaultKeyStatistics.mostRecentQuarter:
                        events["Most Recent Quarter"] = (
                            q.defaultKeyStatistics.mostRecentQuarter.strftime(
                                format="%Y-%m-%d"
                            )
                        )
                    if q.quotes.firstTradeDateMilliseconds:
                        events["First Trade Date"] = datetime.fromtimestamp(
                            timestamp=q.quotes.firstTradeDateMilliseconds / 1000,
                            tz=timezone.utc,
                        ).strftime(format="%Y-%m-%d")
                    if (
                        q.defaultKeyStatistics.lastSplitFactor
                        and q.defaultKeyStatistics.lastSplitDate
                    ):
                        events["Last Split"] = (
                            f"{q.defaultKeyStatistics.lastSplitFactor} on {q.defaultKeyStatistics.lastSplitDate.strftime(format='%Y-%m-%d')}"
                        )

                plugin.print_menu_item(
                    text=f"{q.symbol:{longest_symbol}} {conversion.pad_float(q.current):<7} {q.change} ({q.change_pct})",
                    params=Params(color=q.change_color),
                )

                if len(company_info) > 0:
                    plugin.print_menu_item(text="Company Info", level=1)
                    plugin.print_ordered_dict(
                        data=company_info, justify="left", level=2
                    )
                if len(company_officers) > 0:
                    plugin.print_menu_item(text="Company Officers", level=1)
                    for person, data in company_officers.items():
                        plugin.print_menu_item(text=person, level=2)
                        plugin.print_ordered_dict(data=data, justify="left", level=3)
                if len(key_stats) > 0:
                    plugin.print_menu_item(text="Key Stats", level=1)
                    plugin.print_ordered_dict(data=key_stats, justify="left", level=2)
                if len(dividend_information) > 0:
                    plugin.print_menu_item(text="Dividend Information", level=1)
                    plugin.print_ordered_dict(
                        data=dividend_information, justify="left", level=2
                    )
                if len(valuation_measures) > 0:
                    plugin.print_menu_item(text="Valuation Measures", level=1)
                    plugin.print_ordered_dict(
                        data=valuation_measures, justify="left", level=2
                    )
                if len(events) > 0:
                    plugin.print_menu_item(text="Events", level=1)
                    plugin.print_ordered_dict(data=events, justify="left", level=2)
        else:
            for q in quotes.data:
                plugin.print_menu_item(
                    text=f"{q.symbol:{longest_symbol}} {conversion.pad_float(q.current):<7} {q.change} ({q.change_pct})",
                    params=Params(color=q.change_color),
                )
    else:
        plugin.print_menu_title(
            text=f"{glyphs.cod_graph_line}{glyphs.icon_spacer}Stocks Error",
            params=Params(color="gray"),
        )
        plugin.print_menu_item(text=str(quotes.error))

    plugin.render_footer()


if __name__ == "__main__":
    main()
