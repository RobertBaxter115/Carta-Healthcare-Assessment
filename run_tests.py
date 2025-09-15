#!/usr/bin/env python3
"""
Simple test runner for my healthcare data analysis tool.
Just run this script to execute all the tests and see if everything works.
"""

import subprocess
import sys
import os

def run_tests():
    """Run all the tests using pytest and show the results."""
    print("🧪 Running tests for my healthcare data analysis tool...")
    print("=" * 70)
    
    # Make sure we're in the right directory
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    try:
        # Run pytest with verbose output
        subprocess.run([
            sys.executable, "-m", "pytest", 
            "tests/", 
            "-v", 
            "--tb=short",
            "--color=yes"
        ], check=True)
        
        print("\n" + "=" * 70)
        print("✅ All tests passed successfully!")
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"\n❌ Tests failed with exit code {e.returncode}")
        return False
    except FileNotFoundError:
        print("❌ pytest not found. Please install it with: uv add pytest")
        return False

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)