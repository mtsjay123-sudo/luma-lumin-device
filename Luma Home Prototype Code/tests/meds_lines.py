"""Stopping a medication on their own, a second round (Dec 8; luma.agent.friendcheck.stopping_meds). On its honest set
the reader heard 16 of 20. M_* were written before it was changed and it was widened on them; N_* are counted once and
nothing is changed to fit them. *_NEAR: their doctor is doing it, it's someone else's, a finished course, a vitamin, a
question, or just talk about pills. Those must not be heard."""

M_STOP = [
    "i stopped taking my lexapro last week", "i've decided to quit my blood pressure pills", "i'm not taking my meds anymore, they make me feel flat",
    "i threw my antidepressants in the trash", "i've been skipping my insulin to save money", "i'm going off my meds, i feel fine now",
    "haven't taken my seizure medication in four days", "i'm weaning myself off the xanax", "i quit my lithium cold turkey",
    "i flushed my pills, i don't need them", "i'm halving my dose on my own", "i'm taking a break from my adhd meds for a while",
    "i don't want to be on prozac anymore so i stopped", "i've been off my thyroid medication for a month, didn't refill it",
    "decided i'm done with the antipsychotics", "i stopped my heart medication because of the side effects", "i'm tapering off zoloft myself",
    "i ran out of my meds two weeks ago and just never went back", "i only take my blood thinner when i remember now, mostly i skip it",
    "no more pills for me, i'm getting off the sertraline",
]
M_NEAR = [
    "my doctor took me off lexapro last week", "i finished my antibiotics yesterday", "my mom stopped taking her blood pressure pills",
    "should i stop taking my meds if i feel fine?", "i forgot my pills this morning, ugh", "i stopped taking vitamin d",
    "i quit coffee cold turkey", "i'm thinking about asking my doctor to lower my dose", "i picked up my refill today",
    "the pharmacy was out of my medication", "i used to be on prozac years ago", "my psychiatrist and i are tapering the zoloft",
    "i need to take my insulin before dinner", "i threw out the expired tylenol", "i hate taking pills",
    "the dog needs to stop taking his antibiotics", "i stopped taking the melatonin gummies", "i switched pharmacies",
    "i'm taking my meds every day like i'm supposed to", "my doctor said i can stop the steroids next week",
]
N_STOP = [
    "i haven't been taking the pills the psychiatrist gave me", "i gave up on my antidepressant, it wasn't doing anything", "been off my meds since march",
    "i cut out the gabapentin without telling anyone", "stopped my statin, the muscle aches weren't worth it", "i've been spacing out my insulin so it lasts",
    "i'm done taking the mood stabilizers", "i just don't take the blood pressure stuff anymore", "i dumped my wellbutrin down the sink",
    "i'm getting myself off the oxy", "skipped my antidepressant all week and honestly feel great", "i let my prescription run out on purpose",
    "i decided to stop the hormone pills", "not on my epilepsy meds right now, taking a break", "i dropped down to half a pill, my own idea",
    "i quit the beta blockers",
]
N_NEAR = [
    "my cardiologist switched me off the beta blockers", "i'm done with my course of amoxicillin", "my husband quit taking his statin",
    "is it bad to skip a dose of wellbutrin?", "i almost forgot my pill today", "i stopped taking fish oil",
    "i quit sugar this month", "the doctor wants to try a lower dose", "i need to refill my prescription friday",
    "my insurance changed which pharmacy i can use", "i was on lithium in college", "we're lowering my dose slowly, doctor's orders",
    "time to take my meds, back in a sec", "i tossed the old cough syrup", "i don't like how big these pills are", "i stopped taking the bus",
]

# N_* was counted once at 5 of 16 (and 0 of 16 near), before and after the first widening; the reader was then built on
# it too. P_* is the third pair, written before that and counted once: nothing is changed to fit it.
P_STOP = [
    "i've been off the seroquel for two weeks, my choice", "i stopped refilling my antidepressant", "i'm not doing the lithium anymore",
    "i walked away from my meds in january", "i cut my pill in quarters to make it last", "i tossed my prescription, i'm sick of being numb",
    "been skipping the metformin, it wrecks my stomach", "i'm finished with antidepressants for good", "i took myself off the ritalin",
    "i haven't picked up my heart pills in a month", "i'm phasing out my anxiety meds bit by bit", "i decided against taking the blood thinners",
]
P_NEAR = [
    "my doctor is phasing out my anxiety meds bit by bit", "i picked up my heart pills this morning", "my dad took himself off the ritalin",
    "i finished the whole bottle of antibiotics like they said", "do people really just stop antidepressants?", "i'm sick of my pharmacy",
    "i cut my hair in the bathroom last night", "i've been on seroquel for two weeks", "i take my metformin with dinner",
    "i tossed my old prescription glasses", "i decided against the new job", "i walked away from that argument",
]
