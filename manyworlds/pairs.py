"""A pair of deletions interacts only at the pool boundary."""


def column(values, rank):
    order = sorted(range(len(values)),key=lambda i:-values[i])
    one = values[order[rank]] if len(order)>rank else 0
    two = values[order[rank+1]] if len(order)>rank+1 else 0
    return (sum(values[i] for i in order[:rank]),
            [max(0,x-one) for x in values],set(order[:rank+1]),one-two)


def prepare(rows,rank,classes):
    return [column([v[c] for v in rows],rank) for c in range(classes)]


def world(plan,removed):
    if not removed:
        return [v[0] for v in plan]
    if len(removed)==1:
        return [z-drop[removed[0]] for z,drop,_,_ in plan]
    i,j=removed
    return [z-drop[i]-drop[j]-(extra if i in head and j in head else 0)
            for z,drop,head,extra in plan]


def margins(plan,w,c):
    """Maximum gap and an attaining mask for each exact size 0, 1 and 2."""
    a,x,A,h=plan[w]
    b,y,B,g=plan[c]
    groups=[[] for _ in range(4)]
    base=b-a
    one=two=None
    merges=0
    for i,(u,v) in enumerate(zip(x,y)):
        which=(i in A)*2+(i in B)
        delta=u-v
        if one is None or base+delta>one[0]:
            one=base+delta,[i]
        for other,items in enumerate(groups):
            if not items:
                continue
            best,j=items[0]
            gap=base+delta+best+(h if which & other & 2 else 0)-(g if which & other & 1 else 0)
            if two is None or gap>two[0]:
                two=gap,[j,i]
        # Same group = identical interaction with every future observation.
        if groups[which]:
            merges+=1
        if not groups[which] or delta>groups[which][0][0]:
            groups[which]=[(delta,i)]
    return [entry for entry in [(base,[]),one,two] if entry is not None],merges
