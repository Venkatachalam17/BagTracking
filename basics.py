import pandas as pd

weights = pd.Series([20, 8, 5, 25], index =["Bag1", "Bag2", "Bag3", "Bag4"])

print(weights)

data = {
    "Bag": ["Bag1", "Bag2", "Bag3", "Bag4"],
    "Category": ["Suitcase", "Backpack", "Handbag", "Suitcase"],
    "Weight": [20, 8, 5, 25],
    "Confidence": [0.95, 0.89, 0.92, 0.97]
}

df = pd.DataFrame(data)

print(df)


print(df.head())
print(df.tail())
print(df.shape)
print(df.columns)
print(df.dtypes)
print(df.info())
print(df.describe())