#! /usr/bin/env python
"""
Launcher for Market Intelligence Unit.

Executing this script performs a standalone intelligence sweep, helpful for
debugging data collection without running the full engine.
"""

import os
import sys
import time
import argparse
import logging
from dotenv import load_dotenv

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agents.trend_scanner.market_intelligence import MarketIntelligenceAgent

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [Launcher] - %(levelname)s - %(message)s'
)
logger = logging.getLogger("MarketIntelligence_CLI")

def run_once():
    """Execute a single intelligence cycle."""
    logger.info("Initializing Intelligence Unit...")
    
    agent = MarketIntelligenceAgent()
    
    logger.info("Starting Cross-Platform Scan...")
    report = agent.generate_intelligence_brief()
    
    print("\n" + "="*80)
    print("GRAVITY AI // INTELLIGENCE BRIEFING")
    print("="*80)
    print(report)
    print("\n" + "="*80)
    print("END TRANSMISSION")
    print("="*80)
    
    logger.info("Cycle Complete.")

if __name__ == "__main__":
    load_dotenv()
    run_once() 