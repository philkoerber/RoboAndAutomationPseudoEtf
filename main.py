# region imports
from AlgorithmImports import *
# endregion

class Roboandautomationpseudoetf(QCAlgorithm):

    # Project Outline:
    # 1. Defining a universe of stocks that are relevant to the robotics and automation industry
    # 2. Long entry on price cross above 100-hour SMA with RSI(14) < 70 exit on 10% stop or cross below SMA (after short min hold)
    # 3. Equal-weight positions (target 1/n per name) long only, no leverage
    # 4. Rebalance Monthly
    # Track performance and risk metrics and compare to ROBO ETF

    def initialize(self):
        # Set backtest period (2006-2023 as mentioned in article, but using shorter range for testing)
        self.set_start_date(2020, 1, 1)
        self.set_end_date(2023, 12, 31)
        
        # Set initial capital (increased for multiple positions)
        self.set_cash(50000)
        
        # Define automation and robotics universe
        # Industrial Automation & Robotics
        automation_robotics = [
            "ROK",   # Rockwell Automation
            "TER",   # Teradyne (test automation)
            "CGNX",  # Cognex (machine vision/robotics)
            "ZBRA",  # Zebra Technologies (automation solutions)
            "KEYS",  # Keysight Technologies (test & measurement automation)
            "HON",   # Honeywell (industrial automation)
            "ETN",   # Eaton (power management/automation)
            "EMR",   # Emerson Electric (automation solutions)
            "KDK"    # Kodiak AI
        ]
        
        # Dictionary to store indicators for each symbol
        self.smas = {}
        self.rsis = {}  # RSI to filter overbought conditions
        # Dictionary to track buy prices for each symbol
        self.buy_prices = {}
        # Track entry time to enforce minimum holding period
        self.entry_times = {}
        # Track previous price vs SMA to detect crosses
        self.prev_price_above_sma = {}
        # List to store actual Symbol objects
        self.symbols = []
        
        # Add all equities and create indicators
        for symbol_str in automation_robotics:
            symbol = self.add_equity(symbol_str, Resolution.HOUR).symbol
            self.symbols.append(symbol)
            # Create 100-period SMA for each symbol (100 hours ≈ 4-5 trading days)
            self.smas[symbol] = self.sma(symbol, 100, Resolution.HOUR)
            # Create 14-period RSI to filter overbought conditions
            self.rsis[symbol] = self.rsi(symbol, 14, MovingAverageType.Simple, Resolution.HOUR)
            # Initialize buy price tracking
            self.buy_prices[symbol] = None
            self.entry_times[symbol] = None
            self.prev_price_above_sma[symbol] = False
        
        # Set warmup period to ensure SMAs have enough data (100 hours)
        self.set_warm_up(100, Resolution.HOUR)
        
        # Debug tracking
        self.debug(f"Initialized Moving Average Strategy for {len(self.symbols)} automation & robotics stocks")
        self.debug(f"Universe: {[str(s) for s in self.symbols]}")

    def on_data(self, data: Slice):
        """on_data event is the primary entry point for your algorithm."""
        # Skip if still warming up indicators
        if self.is_warming_up:
            return
        
        # Process each symbol in our universe
        for symbol in self.symbols:
            # Check if SMA is ready for this symbol
            if symbol not in self.smas or not self.smas[symbol].is_ready:
                continue
            
            # Safely get the price data
            if not data.bars.contains_key(symbol):
                continue
            
            bar = data.bars[symbol]
            if bar is None:
                continue
            
            current_price = bar.close
            sma_value = self.smas[symbol].current.value
            rsi_value = self.rsis[symbol].current.value if self.rsis[symbol].is_ready else 50
            
            # Check if we have a position in this symbol
            holding = self.portfolio[symbol]
            is_invested = holding.invested
            
            # Calculate price distance from SMA (percentage)
            price_distance_from_sma = (current_price / sma_value - 1.0) * 100
            
            # Detect actual crosses (price was below SMA, now above)
            price_above_sma = current_price > sma_value
            crossed_above = price_above_sma and not self.prev_price_above_sma[symbol]
            crossed_below = not price_above_sma and self.prev_price_above_sma[symbol]
            self.prev_price_above_sma[symbol] = price_above_sma
            
            # Strategy Logic:
            # 1. Buy when: crosses above SMA AND RSI < 70 (not overbought)
            #    AND price > 0.3% above SMA (slight confirmation, not too strict)
            if not is_invested:
                if crossed_above and rsi_value < 70 and price_distance_from_sma > 0.3:
                    position_size = 1.0 / len(self.symbols)
                    self.set_holdings(symbol, position_size)
                    self.buy_prices[symbol] = current_price
                    self.entry_times[symbol] = self.time
                    self.debug(f"Bought {symbol} at ${current_price:.2f} (SMA: ${sma_value:.2f}, RSI: {rsi_value:.1f})")
            
            # 2. Sell on stop-loss OR when price crosses below SMA (trend reversal)
            #    BUT require minimum holding period of 2 hours to avoid quick whipsaws
            elif is_invested:
                buy_price = self.buy_prices.get(symbol)
                entry_time = self.entry_times.get(symbol)
                if buy_price is not None and entry_time is not None:
                    # Minimum holding period: 2 hours (reduced from 4)
                    min_hold_hours = 2
                    hours_held = (self.time - entry_time).total_seconds() / 3600
                    
                    stop_loss_price = buy_price * 0.90
                    # Allow stop-loss immediately, but require minimum hold for trend reversal exits
                    if current_price < stop_loss_price or (crossed_below and hours_held >= min_hold_hours):
                        reason = "Stop loss" if current_price < stop_loss_price else "Trend reversal"
                        self.liquidate(symbol)
                        self.debug(f"Sold {symbol} at ${current_price:.2f} ({reason})")
                        self.buy_prices[symbol] = None
                        self.entry_times[symbol] = None