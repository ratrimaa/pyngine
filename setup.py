from setuptools import setup, find_packages
from pathlib import Path

here = Path(__file__).parent
long_description = (here / "README.md").read_text(encoding="utf-8")

setup(
    name="pyngine",
    version="0.1.0",
    author="ratrima",
    description="Lightweight async web scraping/crawling framework",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/ratrimaa/pyngine",
    packages=find_packages(exclude=["tests", "examples"]),
    python_requires=">=3.11",
    install_requires=[
        "aiohttp>=3.9,<4.0",
        "rich>=13.0",
    ],
    extras_require={
        "dev": ["pytest>=7", "pytest-asyncio>=0.21"],
    },
    entry_points={
        "console_scripts": [
            "pyngine=pyngine.cli:main",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Framework :: AsyncIO",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Internet :: WWW/HTTP :: Indexing/Search",
        "Typing :: Typed",
    ],
    license="MIT",
)
