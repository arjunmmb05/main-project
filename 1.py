import matplotlib.pyplot as plt
import seaborn as sns

df= sns.load_dataset('iris')


sns.scatterplot(data=df, x='species', y='petal_width')

plt.title("Scatterplot")
plt.xlabel("Species")
plt.ylabel("Petal width")
plt.show()