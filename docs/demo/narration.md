# CoatBank | Final narration

Winter Hacks 2026 · 2 minutes 48 seconds · English

## The last jacket

**00:00.28 – 00:05.87**<br>
The last person needs a small jacket. Someone just donated a large. Can we still help them?

**00:06.62 – 00:11.87**<br>
Yes. B can wear the large. That frees up a medium for A, and the small goes to C.

**00:13.62 – 00:20.17**<br>
Direct assignment would leave C waiting. By moving two jackets, we go from two out of three matched to all three.

**00:22.00 – 00:30.09**<br>
CoatBank covers as many requests as possible, then considers urgency, fit and distance while changing as few assignments as it can.

## An urgent request in Delhi

**00:31.55 – 00:37.42**<br>
In our Delhi sample, we have twenty jackets for twenty-five requests. Five people are still waiting.

**00:38.80 – 00:44.05**<br>
One jacket is in transit. Another has been delivered. Their destinations are locked.

**00:45.20 – 00:53.52**<br>
Now the shelter needs a jacket urgently. Request twenty-one accepts a medium, so jacket five moves from request five to twenty-one.

**00:54.35 – 00:59.70**<br>
We still have twenty matches. Now one critical request is covered, and we can see who waits.

## Two volunteers

**01:01.50 – 01:06.32**<br>
What happens when two volunteers reach for the same jacket? Let's have them both claim it.

**01:08.55 – 01:13.61**<br>
One claim goes through. The other is rejected, and CoatBank suggests a different jacket.

**01:15.85 – 01:21.82**<br>
Now let's claim different jackets. Both succeed. Look at the retry count for the second volunteer.

**01:22.85 – 01:32.51**<br>
We controlled the timing so both volunteers started on the same version. The first claim changed it, so the second volunteer's app checked again and retried once.

## A donation in Hinglish

**01:34.00 – 01:37.95**<br>
Back at the collection point, a volunteer types a donation in Hinglish.

**01:39.50 – 01:45.17**<br>
Local rules pick out one large jacket at Kashmere Gate. There's no language model involved.

**01:46.60 – 01:51.42**<br>
I check the size, tag and location, then preview the plan before I confirm.

## Recovering a lost reply

**01:53.40 – 01:57.97**<br>
This time, our browser test drops the reply after the donation is saved.

**02:00.00 – 02:05.89**<br>
The list already shows three matches. Before the retry, we're at version four, with four transactions.

**02:07.25 – 02:12.07**<br>
Let's retry that same action. Still version four, still four transactions.

**02:13.35 – 02:19.22**<br>
CoatBank found the saved receipt and returned the original result. No duplicate donation.

## The local AWS trace

**02:20.15 – 02:27.06**<br>
Here's the actual Python trace. The Strands Agents donation tool calls the same service as the manual form.

**02:28.00 – 02:36.73**<br>
DynamoDB Local checks the version and saves the receipt and plan together. The retry reads that receipt. No cloud services were used.

## Back to the packing list

**02:38.00 – 02:45.66**<br>
Three jackets planned. None delivered yet. Now each volunteer can see who gets which jacket, and whether it's already on the way.
