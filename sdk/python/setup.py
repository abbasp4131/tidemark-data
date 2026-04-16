from setuptools import setup, find_packages

setup(
    name="tidemarkdata",
    version="1.0.0",
    description="Python SDK for Tidemark Data — alternative data for long/short equity funds",
    long_description=open("README.md").read() if __import__("os").path.exists("README.md") else "",
    long_description_content_type="text/markdown",
    author="Tidemark Data",
    author_email="support@tidemarkdata.com",
    url="https://tidemarkdata.com",
    packages=find_packages(),
    install_requires=["requests>=2.28.0"],
    extras_require={"pandas": ["pandas>=1.5.0"]},
    python_requires=">=3.9",
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Topic :: Office/Business :: Financial",
        "Topic :: Scientific/Engineering :: Information Analysis",
    ],
    keywords="hedge fund alternative data insider trading SEC EDGAR finance API",
)
