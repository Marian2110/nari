#!/usr/bin/env python3
"""
Script to create database tables
"""
import os
import sys

# Add the backend directory to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.domain.entities.database import create_tables

if __name__ == "__main__":
    print("🔧 Checking and ensuring database tables exist...")
    try:
        create_tables()
        print("✅ Database tables verified/created successfully!")
    except Exception as e:
        print(f"❌ Error ensuring database tables: {e}")
        sys.exit(1)
