import K0Q.Environment

namespace K0Q

inductive Term (B : Type) [K0Base B]
  | literal (value : ParamValue B)
  | param (name : ParamName)

inductive Predicate (B : Type) [K0Base B]
  | nodeType (sort : NodeSort)
  | edgeType (sort : EdgeSort)
  | anchoredNodeId (term : Term B)
  | anchoredEdgeId (term : Term B)
  | attributeEquals (name : AttrName B) (term : Term B)
  | scopeContainedIn (term : Term B)
  | validTimeIntersects (term : Term B)
  | timeUnknown

inductive Direction | forward | backward
  deriving DecidableEq, Repr

structure Projection (B : Type) [K0Base B] where
  nodeSorts : List NodeSort
  edgeSorts : List EdgeSort
  attrs : List (AttrName B)

inductive Query (B : Type) [K0Base B]
  | select (predicate : Predicate B)
  | and (left right : Query B)
  | or (left right : Query B)
  | traverse (edgeSort : EdgeSort) (direction : Direction) (query : Query B)
  | restrictScope (scope : Term B) (query : Query B)
  | restrictTime (time : Term B) (query : Query B)
  | project (projection : Projection B) (query : Query B)
  | provenanceClosure (query : Query B)
  | boundaryClosure (query : Query B)

end K0Q
