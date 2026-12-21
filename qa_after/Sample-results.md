# VOID WALKER sample verification

Three variations per seed. FastAPI used temporary PostgreSQL tables. These sets are separate from saved history. The times below are from the latest run of each seed.

## 1. Explain the difference between a stack and a queue with real-world examples.

Qwen scenarios with structured answer keys · 19.2 s · 3 saved in temporary tables

**1. Hospital: three patient records arrive in order A, B, C. Compare a stack with a queue. In what order would each remove all three after the arrivals?**

A stack uses LIFO (last in, first out), so it removes C, B, A. A queue uses FIFO (first in, first out), so it removes A, B, C.

**2. Bank: three loan applications arrive in order D, E, F. Which would a stack remove first, and which would a queue remove first? Explain the difference.**

A stack removes F, the newest item, under LIFO. A queue removes D, the oldest item, under FIFO.

**3. School: two registration forms arrive, G then H. One is removed before I arrives. Compare the contents of a stack and queue in next-removal order after these events.**

The stack pops H first and then holds I, G in LIFO order. The queue removes G first and then holds H, I in FIFO order.

## 2. Explain database normalization and its role in reducing data redundancy with a suitable example.

Qwen scenarios with structured answer keys · 5.1 s · 3 saved in temporary tables

**1. Each order record stores the ID and name of its associated customer. Many records can refer to the same customer. Explain how database normalization reduces redundancy if the ID determines the name.**

Store each customer name once in a customer table keyed by its ID. The order table keeps that ID as a foreign key. A name change then requires one update instead of repeated edits.

**2. A hospital name is copied into 40 different patient records for the same hospital ID. Explain how database normalization reduces redundancy when the name changes.**

Without normalization, 40 copies must change together. Store the name once in a hospital table keyed by ID. Reference it from each patient through a foreign key. Only one name needs updating.

**3. Two review records contain conflicting names for the same restaurant ID. Each ID has one current name. How can database normalization prevent this redundancy?**

Store exactly one current name per restaurant ID in a separate table with that ID as its primary key. Each review references it by foreign key. Joining on the ID retrieves the same name for both records.

## 3. What is deadlock in an operating system? Explain the four necessary conditions for deadlock.

Rule-based generation · 0.1 s · 3 saved in temporary tables

**1. Two processes each hold a device and request the other device (printer and scanner). Define deadlock and explain its four necessary conditions here.**

Deadlock means each waits indefinitely for a resource held by the other. Mutual exclusion means each resource has one owner. Hold and wait means each keeps one while requesting another. No preemption means resources cannot be forcibly taken. Circular wait occurs when the printer owner waits for the scanner owner and vice versa.

**2. One thread holds a file lock and waits for a database lock. A second thread does the reverse. Explain deadlock and identify the four necessary conditions.**

Deadlock means each waits indefinitely for a resource held by the other. Mutual exclusion means each resource has one owner. Hold and wait means each keeps one while requesting another. No preemption means resources cannot be forcibly taken. Circular wait occurs when the file lock owner waits for the database lock owner and vice versa.

**3. A backup job and a restore job acquire a tape drive and a network adapter in opposite orders. What is deadlock? Explain the four conditions needed for this risk to become a deadlock.**

Deadlock means each waits indefinitely for a resource held by the other. Mutual exclusion means each resource has one owner. Hold and wait means each keeps one while requesting another. No preemption means resources cannot be forcibly taken. Circular wait occurs when the tape drive owner waits for the network adapter owner and vice versa.

## 4. Explain the difference between supervised and unsupervised learning with suitable applications.

Qwen scenarios with structured answer keys · 4.3 s · 3 saved in temporary tables

**1. Compare supervised and unsupervised learning for customer reviews about hospital. How would predicting the label “sentiment” differ from discovering groups?**

Supervised classification uses labeled examples to predict “sentiment” for new records. Unsupervised clustering groups records by feature similarity without those labels. The clusters need not match the target categories.

**2. You have customer reviews about gym without labels. Compare unsupervised grouping with supervised prediction of the category “complaint type”. What extra data would you need?**

Unsupervised clustering groups records by similar features without target labels. Supervised learning needs examples labeled with the correct “complaint type” category to learn a predictor.

**3. A team clusters customer reviews about office and assumes the clusters correspond to known “rating” categories. Compare this unsupervised approach with supervised classification.**

Unsupervised clusters reflect feature similarity and may cross category boundaries. Supervised classification learns from labeled examples of “rating” and can be evaluated on held-out labeled records.

## 5. Compare TCP and UDP in terms of reliability, speed, and real-world applications.

Qwen scenarios with structured answer keys · 3.9 s · 3 saved in temporary tables

**1. Online tutoring: compare TCP and UDP for a file download and live voice chat. Discuss reliability and latency.**

TCP provides an ordered, reliable byte stream for files. Retransmissions can delay later data. UDP offers lower protocol overhead without guaranteed delivery or ordering. Voice chat can discard late packets instead of waiting for retransmission. Neither guarantees lower latency.

**2. Medical consultation: a voice packet is lost during a call. Compare the latency and reliability trade-offs of TCP and UDP here and for downloading a document.**

TCP retransmits missing data and delivers bytes in order, useful for a complete document but potentially delaying audio. UDP can let later voice packets arrive without waiting for lost ones. The application must handle missing or reordered packets.

**3. Sales training: a designer says UDP is always faster than TCP. Evaluate that claim for a live audio channel and a software update, considering reliability.**

UDP has lower transport overhead but no guaranteed speed, delivery or ordering. It can suit live audio that tolerates losses. TCP supplies reliable ordered delivery for an update, though recovery from packet loss can add delay.

## 6. Solve the quadratic equation x² - 7x + 12 = 0 using the factorization method.

Rule-based generation · 0.1 s · 3 saved in temporary tables

**1. Factor and solve x² - 12x + 27 = 0.**

(x - 3)(x - 9) = 0, so x = 3 or x = 9.

**2. Find both roots by factoring x² - 14x - 15 = 0.**

(x + 1)(x - 15) = 0, so x = -1 or x = 15.

**3. Use factorization to solve x² + 9x + 18 = 0.**

(x + 3)(x + 6) = 0, so x = -3 or x = -6.

## 7. A rectangular garden has a length of 24 meters and a width of 16 meters. Calculate its area and perimeter.

Rule-based generation · 0.1 s · 3 saved in temporary tables

**1. A rectangular playground measures 11 m by 10 m. Find its area and perimeter.**

Area = 11 × 10 = 110 m². Perimeter = 2 × (11 + 10) = 42 m.

**2. Find the perimeter and area of a rectangular exhibition hall 23 m wide and 10 m tall.**

Area = 23 × 10 = 230 m². Perimeter = 2 × (23 + 10) = 66 m.

**3. A rectangular courtyard has sides of 35 m and 25 m. What area needs paving and what is the perimeter?**

Area = 35 × 25 = 875 m². Perimeter = 2 × (35 + 25) = 120 m.

## 8. A car of mass 1200 kg is moving at a velocity of 20 m/s. Calculate its kinetic energy.

Qwen generation and review · 38.0 s · 3 saved in temporary tables

**1. A 7 kg model airplane is flying at a speed of 10 m/s. Determine the kinetic energy of the model.**

0.5 * 7 * 10^2 = 350 J

**2. A 100 kg skier is sliding down a slope at 6 m/s. Find the kinetic energy of the skier.**

0.5 * 100 * 6^2 = 1800 J

**3. A 3 kg ball is thrown with a velocity of 25 m/s. Calculate the kinetic energy of the ball.**

0.5 * 3 * 25^2 = 937.5 J

## 9. A shopkeeper purchases a product for ₹800 and sells it for ₹1000. Calculate the profit percentage.

Rule-based generation · 0.1 s · 3 saved in temporary tables

**1. A book dealer buys a collection for ₹2800 and sells it for ₹3640. Find the profit percentage.**

Profit = ₹3640 − ₹2800 = ₹840. Profit percentage = (840/2800) × 100 = 30%.

**2. A bicycle costs a retailer ₹2800. What is the percentage profit if it sells for ₹3920?**

Profit = ₹3920 − ₹2800 = ₹1120. Profit percentage = (1120/2800) × 100 = 40%.

**3. A shop receives ₹5590 for a speaker bought for ₹4300. Express the profit as a percentage of cost.**

Profit = ₹5590 − ₹4300 = ₹1290. Profit percentage = (1290/4300) × 100 = 30%.

## 10. A can complete a task in 12 days and B can complete the same task in 18 days. How many days will they take to complete it together?

Rule-based generation · 0.1 s · 3 saved in temporary tables

**1. Two pumps fill a tank individually in 8 and 6 hours. How long will they take together at constant, additive rates?**

Together they finish 1/8 + 1/6 of the job per hour. Time = 1 / (1/8 + 1/6) = 24/7 hours.

**2. One crew can pave a road in 14 hours and another can pave it in 28 hours. How long will they take together at constant, additive rates?**

Together they finish 1/14 + 1/28 of the job per hour. Time = 1 / (1/14 + 1/28) = 28/3 hours.

**3. Two machines can each process the same batch alone in 22 hours and 13 hours respectively. How long will they take together at constant, additive rates?**

Together they finish 1/22 + 1/13 of the job per hour. Time = 1 / (1/22 + 1/13) = 286/35 hours.

## 11. Write a Python program to find the second largest distinct element in a list without using the built-in sort function.

Rule-based generation · 0.1 s · 3 saved in temporary tables

**1. Write a Python function second(scores) to return the second largest distinct integer without sort or sorted. Return None if absent. Test with [25, 25, -13, 2, -13].**

~~~
def second(scores):
    values = set(scores)
    if len(values) < 2:
        return None
    values.remove(max(values))
    return max(values)

print(second([25, 25, -13, 2, -13]))  # 2
~~~

**2. Write a Python function second(temperatures) to return the second largest distinct integer without sort or sorted. Return None if absent. Test with [68, 20, 20, 68, 53].**

~~~
def second(temperatures):
    if not temperatures:
        return None
    top = max(temperatures)
    return max((x for x in temperatures if x < top), default=None)

print(second([68, 20, 20, 68, 53]))  # 53
~~~

**3. Write a Python function second(balances) to return the second largest distinct integer without sort or sorted. Return None if absent. Test with [71, 3, 3, 71, 36].**

~~~
def second(balances):
    first = runner = None
    for x in balances:
        if first is None or x > first:
            runner, first = first, x
        elif x != first and (runner is None or x > runner):
            runner = x
    return runner

print(second([71, 3, 3, 71, 36]))  # 36
~~~

## 12. Explain method overloading and method overriding in Java with suitable code examples.

Rule-based generation · 0.1 s · 3 saved in temporary tables

**1. Explain Java method overloading and overriding using Printer and PhotoPrinter. Show print() and print(String), then override the no-argument method.**

~~~
class Printer {
    String print() { return "base"; }
    String print(String value) { return "input " + value; }
}
class PhotoPrinter extends Printer {
    @Override String print() { return "child"; }
}

Overloading uses different parameter lists in Printer, selected at compile time. Overriding replaces the inherited no-argument implementation in PhotoPrinter. Runtime dispatch selects it even through a Printer reference.
~~~

**2. Explain Java method overloading and overriding using Player and VideoPlayer. Show play() and play(int), then override the no-argument method.**

~~~
class Player {
    String play() { return "base"; }
    String play(int value) { return "input " + value; }
}
class VideoPlayer extends Player {
    @Override String play() { return "child"; }
}

Overloading uses different parameter lists in Player, selected at compile time. Overriding replaces the inherited no-argument implementation in VideoPlayer. Runtime dispatch selects it even through a Player reference.
~~~

**3. Explain Java method overloading and overriding using Shape and Circle. Show draw() and draw(double), then override the no-argument method.**

~~~
class Shape {
    String draw() { return "base"; }
    String draw(double value) { return "input " + value; }
}
class Circle extends Shape {
    @Override String draw() { return "child"; }
}

Overloading uses different parameter lists in Shape, selected at compile time. Overriding replaces the inherited no-argument implementation in Circle. Runtime dispatch selects it even through a Shape reference.
~~~

## 13. Explain how CPU cache memory improves processor performance by reducing memory access time.

Qwen generation and review · 15.7 s · 3 saved in temporary tables

**1. Describe how storing frequently reused nearby data in CPU cache reduces latency in matrix processing tasks.**

Storing matrix elements in cache reduces latency by avoiding main memory accesses for frequently accessed elements.

**2. Explain how CPU cache improves performance during image filtering operations.**

Cache holds frequently accessed pixel data, reducing the need for main memory reads and writes.

**3. Describe how CPU cache memory benefits game loop execution in real-time applications.**

Cache stores recently accessed game state data, minimizing main memory access delays.
