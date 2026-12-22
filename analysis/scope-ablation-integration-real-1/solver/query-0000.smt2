(set-option :auto_config false)
(set-option :smt.mbqi false)
(set-option :smt.case_split 3)
(set-option :smt.qi.eager_threshold 100.0)
(set-option :smt.delay_units true)
(set-option :smt.arith.solver 2)
(set-option :smt.arith.nl false)
(set-option :pi.enabled false)
(set-option :rewriter.sort_disjunctions false)
(declare-sort %%Function%% 0)
(declare-sort FuelId 0)
(declare-sort Fuel 0)
(declare-const zero Fuel)
(declare-fun succ (Fuel) Fuel)
(declare-fun fuel_bool (FuelId) Bool)
(declare-fun fuel_bool_default (FuelId) Bool)
(declare-const fuel_defaults Bool)
(assert
 (=>
  fuel_defaults
  (forall ((id FuelId)) (!
    (= (fuel_bool id) (fuel_bool_default id))
    :pattern ((fuel_bool id))
    :qid prelude_fuel_defaults
    :skolemid skolem_prelude_fuel_defaults
))))
(declare-datatypes ((fndef 0)) (((fndef_singleton))))
(declare-sort Poly 0)
(declare-sort Height 0)
(declare-fun I (Int) Poly)
(declare-fun B (Bool) Poly)
(declare-fun R (Real) Poly)
(declare-fun F (fndef) Poly)
(declare-fun %I (Poly) Int)
(declare-fun %B (Poly) Bool)
(declare-fun %R (Poly) Real)
(declare-fun %F (Poly) fndef)
(declare-sort Type 0)
(declare-const BOOL Type)
(declare-const INT Type)
(declare-const NAT Type)
(declare-const REAL Type)
(declare-const CHAR Type)
(declare-const USIZE Type)
(declare-const ISIZE Type)
(declare-const TYPE%tuple%0. Type)
(declare-fun UINT (Int) Type)
(declare-fun SINT (Int) Type)
(declare-fun FLOAT (Int) Type)
(declare-fun CONST_INT (Int) Type)
(declare-fun CONST_BOOL (Bool) Type)
(declare-sort Dcr 0)
(declare-const $ Dcr)
(declare-const $slice Dcr)
(declare-const $dyn Dcr)
(declare-fun DST (Dcr) Dcr)
(declare-fun REF (Dcr) Dcr)
(declare-fun MUT_REF (Dcr) Dcr)
(declare-fun BOX (Dcr Type Dcr) Dcr)
(declare-fun RC (Dcr Type Dcr) Dcr)
(declare-fun ARC (Dcr Type Dcr) Dcr)
(declare-fun GHOST (Dcr) Dcr)
(declare-fun TRACKED (Dcr) Dcr)
(declare-fun NEVER (Dcr) Dcr)
(declare-fun CONST_PTR (Dcr) Dcr)
(declare-fun ARRAY (Dcr Type Dcr Type) Type)
(declare-fun MUTREF (Dcr Type) Type)
(declare-fun SLICE (Dcr Type) Type)
(declare-const STRSLICE Type)
(declare-const ALLOCATOR_GLOBAL Type)
(declare-fun PTR (Dcr Type) Type)
(declare-fun has_type (Poly Type) Bool)
(declare-fun sized (Dcr) Bool)
(declare-fun as_type (Poly Type) Poly)
(declare-fun mk_fun (%%Function%%) %%Function%%)
(declare-fun const_int (Type) Int)
(declare-fun const_bool (Type) Bool)
(declare-fun mut_ref_current% (Poly) Poly)
(declare-fun mut_ref_future% (Poly) Poly)
(declare-fun mut_ref_update_current% (Poly Poly) Poly)
(assert
 (forall ((m Poly) (arg Poly)) (!
   (= (mut_ref_current% (mut_ref_update_current% m arg)) arg)
   :pattern ((mut_ref_update_current% m arg))
   :qid prelude_mut_ref_update_current_current
   :skolemid skolem_prelude_mut_ref_update_current_current
)))
(assert
 (forall ((m Poly) (arg Poly)) (!
   (= (mut_ref_future% (mut_ref_update_current% m arg)) (mut_ref_future% m))
   :pattern ((mut_ref_update_current% m arg))
   :qid prelude_mut_ref_update_current_future
   :skolemid skolem_prelude_mut_ref_update_current_future
)))
(assert
 (forall ((m Poly) (d Dcr) (t Type)) (!
   (=>
    (has_type m (MUTREF d t))
    (has_type (mut_ref_current% m) t)
   )
   :pattern ((has_type m (MUTREF d t)) (mut_ref_current% m))
   :qid prelude_mut_ref_current_has_type
   :skolemid skolem_prelude_mut_ref_current_has_type
)))
(assert
 (forall ((m Poly) (d Dcr) (t Type)) (!
   (=>
    (has_type m (MUTREF d t))
    (has_type (mut_ref_future% m) t)
   )
   :pattern ((has_type m (MUTREF d t)) (mut_ref_future% m))
   :qid prelude_mut_ref_current_has_type
   :skolemid skolem_prelude_mut_ref_current_has_type
)))
(assert
 (forall ((m Poly) (d Dcr) (t Type) (arg Poly)) (!
   (=>
    (and
     (has_type m (MUTREF d t))
     (has_type arg t)
    )
    (has_type (mut_ref_update_current% m arg) (MUTREF d t))
   )
   :pattern ((has_type m (MUTREF d t)) (mut_ref_update_current% m arg))
   :qid prelude_mut_ref_update_has_type
   :skolemid skolem_prelude_mut_ref_update_has_type
)))
(assert
 (forall ((d Dcr)) (!
   (=>
    (sized d)
    (sized (DST d))
   )
   :pattern ((sized (DST d)))
   :qid prelude_sized_decorate_struct_inherit
   :skolemid skolem_prelude_sized_decorate_struct_inherit
)))
(assert
 (forall ((d Dcr)) (!
   (sized (REF d))
   :pattern ((sized (REF d)))
   :qid prelude_sized_decorate_ref
   :skolemid skolem_prelude_sized_decorate_ref
)))
(assert
 (forall ((d Dcr)) (!
   (sized (MUT_REF d))
   :pattern ((sized (MUT_REF d)))
   :qid prelude_sized_decorate_mut_ref
   :skolemid skolem_prelude_sized_decorate_mut_ref
)))
(assert
 (forall ((d Dcr) (t Type) (d2 Dcr)) (!
   (sized (BOX d t d2))
   :pattern ((sized (BOX d t d2)))
   :qid prelude_sized_decorate_box
   :skolemid skolem_prelude_sized_decorate_box
)))
(assert
 (forall ((d Dcr) (t Type) (d2 Dcr)) (!
   (sized (RC d t d2))
   :pattern ((sized (RC d t d2)))
   :qid prelude_sized_decorate_rc
   :skolemid skolem_prelude_sized_decorate_rc
)))
(assert
 (forall ((d Dcr) (t Type) (d2 Dcr)) (!
   (sized (ARC d t d2))
   :pattern ((sized (ARC d t d2)))
   :qid prelude_sized_decorate_arc
   :skolemid skolem_prelude_sized_decorate_arc
)))
(assert
 (forall ((d Dcr)) (!
   (sized (GHOST d))
   :pattern ((sized (GHOST d)))
   :qid prelude_sized_decorate_ghost
   :skolemid skolem_prelude_sized_decorate_ghost
)))
(assert
 (forall ((d Dcr)) (!
   (sized (TRACKED d))
   :pattern ((sized (TRACKED d)))
   :qid prelude_sized_decorate_tracked
   :skolemid skolem_prelude_sized_decorate_tracked
)))
(assert
 (forall ((d Dcr)) (!
   (sized (NEVER d))
   :pattern ((sized (NEVER d)))
   :qid prelude_sized_decorate_never
   :skolemid skolem_prelude_sized_decorate_never
)))
(assert
 (forall ((d Dcr)) (!
   (sized (CONST_PTR d))
   :pattern ((sized (CONST_PTR d)))
   :qid prelude_sized_decorate_const_ptr
   :skolemid skolem_prelude_sized_decorate_const_ptr
)))
(assert
 (sized $)
)
(assert
 (forall ((i Int)) (!
   (= i (const_int (CONST_INT i)))
   :pattern ((CONST_INT i))
   :qid prelude_type_id_const_int
   :skolemid skolem_prelude_type_id_const_int
)))
(assert
 (forall ((b Bool)) (!
   (= b (const_bool (CONST_BOOL b)))
   :pattern ((CONST_BOOL b))
   :qid prelude_type_id_const_bool
   :skolemid skolem_prelude_type_id_const_bool
)))
(assert
 (forall ((b Bool)) (!
   (has_type (B b) BOOL)
   :pattern ((has_type (B b) BOOL))
   :qid prelude_has_type_bool
   :skolemid skolem_prelude_has_type_bool
)))
(assert
 (forall ((r Real)) (!
   (has_type (R r) REAL)
   :pattern ((has_type (R r) REAL))
   :qid prelude_has_type_real
   :skolemid skolem_prelude_has_type_real
)))
(assert
 (forall ((x Poly) (t Type)) (!
   (and
    (has_type (as_type x t) t)
    (=>
     (has_type x t)
     (= x (as_type x t))
   ))
   :pattern ((as_type x t))
   :qid prelude_as_type
   :skolemid skolem_prelude_as_type
)))
(assert
 (forall ((x %%Function%%)) (!
   (= (mk_fun x) x)
   :pattern ((mk_fun x))
   :qid prelude_mk_fun
   :skolemid skolem_prelude_mk_fun
)))
(assert
 (forall ((x Bool)) (!
   (= x (%B (B x)))
   :pattern ((B x))
   :qid prelude_unbox_box_bool
   :skolemid skolem_prelude_unbox_box_bool
)))
(assert
 (forall ((x Int)) (!
   (= x (%I (I x)))
   :pattern ((I x))
   :qid prelude_unbox_box_int
   :skolemid skolem_prelude_unbox_box_int
)))
(assert
 (forall ((x Real)) (!
   (= x (%R (R x)))
   :pattern ((R x))
   :qid prelude_unbox_box_real
   :skolemid skolem_prelude_unbox_box_real
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x BOOL)
    (= x (B (%B x)))
   )
   :pattern ((has_type x BOOL))
   :qid prelude_box_unbox_bool
   :skolemid skolem_prelude_box_unbox_bool
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x INT)
    (= x (I (%I x)))
   )
   :pattern ((has_type x INT))
   :qid prelude_box_unbox_int
   :skolemid skolem_prelude_box_unbox_int
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x NAT)
    (= x (I (%I x)))
   )
   :pattern ((has_type x NAT))
   :qid prelude_box_unbox_nat
   :skolemid skolem_prelude_box_unbox_nat
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x USIZE)
    (= x (I (%I x)))
   )
   :pattern ((has_type x USIZE))
   :qid prelude_box_unbox_usize
   :skolemid skolem_prelude_box_unbox_usize
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x ISIZE)
    (= x (I (%I x)))
   )
   :pattern ((has_type x ISIZE))
   :qid prelude_box_unbox_isize
   :skolemid skolem_prelude_box_unbox_isize
)))
(assert
 (forall ((bits Int) (x Poly)) (!
   (=>
    (has_type x (UINT bits))
    (= x (I (%I x)))
   )
   :pattern ((has_type x (UINT bits)))
   :qid prelude_box_unbox_uint
   :skolemid skolem_prelude_box_unbox_uint
)))
(assert
 (forall ((bits Int) (x Poly)) (!
   (=>
    (has_type x (SINT bits))
    (= x (I (%I x)))
   )
   :pattern ((has_type x (SINT bits)))
   :qid prelude_box_unbox_sint
   :skolemid skolem_prelude_box_unbox_sint
)))
(assert
 (forall ((bits Int) (x Poly)) (!
   (=>
    (has_type x (FLOAT bits))
    (= x (I (%I x)))
   )
   :pattern ((has_type x (FLOAT bits)))
   :qid prelude_box_unbox_sint
   :skolemid skolem_prelude_box_unbox_sint
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x CHAR)
    (= x (I (%I x)))
   )
   :pattern ((has_type x CHAR))
   :qid prelude_box_unbox_char
   :skolemid skolem_prelude_box_unbox_char
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x REAL)
    (= x (R (%R x)))
   )
   :pattern ((has_type x REAL))
   :qid prelude_box_unbox_real
   :skolemid skolem_prelude_box_unbox_real
)))
(declare-fun ext_eq (Bool Type Poly Poly) Bool)
(assert
 (forall ((deep Bool) (t Type) (x Poly) (y Poly)) (!
   (= (= x y) (ext_eq deep t x y))
   :pattern ((ext_eq deep t x y))
   :qid prelude_ext_eq
   :skolemid skolem_prelude_ext_eq
)))
(declare-const SZ Int)
(assert
 (or
  (= SZ 32)
  (= SZ 64)
))
(declare-fun uHi (Int) Int)
(declare-fun iLo (Int) Int)
(declare-fun iHi (Int) Int)
(assert
 (= (uHi 8) 256)
)
(assert
 (= (uHi 16) 65536)
)
(assert
 (= (uHi 32) 4294967296)
)
(assert
 (= (uHi 64) 18446744073709551616)
)
(assert
 (= (uHi 128) (+ 1 340282366920938463463374607431768211455))
)
(assert
 (= (iLo 8) (- 128))
)
(assert
 (= (iLo 16) (- 32768))
)
(assert
 (= (iLo 32) (- 2147483648))
)
(assert
 (= (iLo 64) (- 9223372036854775808))
)
(assert
 (= (iLo 128) (- 170141183460469231731687303715884105728))
)
(assert
 (= (iHi 8) 128)
)
(assert
 (= (iHi 16) 32768)
)
(assert
 (= (iHi 32) 2147483648)
)
(assert
 (= (iHi 64) 9223372036854775808)
)
(assert
 (= (iHi 128) 170141183460469231731687303715884105728)
)
(declare-fun nClip (Int) Int)
(declare-fun uClip (Int Int) Int)
(declare-fun iClip (Int Int) Int)
(declare-fun charClip (Int) Int)
(assert
 (forall ((i Int)) (!
   (and
    (<= 0 (nClip i))
    (=>
     (<= 0 i)
     (= i (nClip i))
   ))
   :pattern ((nClip i))
   :qid prelude_nat_clip
   :skolemid skolem_prelude_nat_clip
)))
(assert
 (forall ((bits Int) (i Int)) (!
   (and
    (<= 0 (uClip bits i))
    (< (uClip bits i) (uHi bits))
    (=>
     (and
      (<= 0 i)
      (< i (uHi bits))
     )
     (= i (uClip bits i))
   ))
   :pattern ((uClip bits i))
   :qid prelude_u_clip
   :skolemid skolem_prelude_u_clip
)))
(assert
 (forall ((bits Int) (i Int)) (!
   (and
    (<= (iLo bits) (iClip bits i))
    (< (iClip bits i) (iHi bits))
    (=>
     (and
      (<= (iLo bits) i)
      (< i (iHi bits))
     )
     (= i (iClip bits i))
   ))
   :pattern ((iClip bits i))
   :qid prelude_i_clip
   :skolemid skolem_prelude_i_clip
)))
(assert
 (forall ((i Int)) (!
   (and
    (or
     (and
      (<= 0 (charClip i))
      (<= (charClip i) 55295)
     )
     (and
      (<= 57344 (charClip i))
      (<= (charClip i) 1114111)
    ))
    (=>
     (or
      (and
       (<= 0 i)
       (<= i 55295)
      )
      (and
       (<= 57344 i)
       (<= i 1114111)
     ))
     (= i (charClip i))
   ))
   :pattern ((charClip i))
   :qid prelude_char_clip
   :skolemid skolem_prelude_char_clip
)))
(declare-fun uInv (Int Int) Bool)
(declare-fun iInv (Int Int) Bool)
(declare-fun charInv (Int) Bool)
(assert
 (forall ((bits Int) (i Int)) (!
   (= (uInv bits i) (and
     (<= 0 i)
     (< i (uHi bits))
   ))
   :pattern ((uInv bits i))
   :qid prelude_u_inv
   :skolemid skolem_prelude_u_inv
)))
(assert
 (forall ((bits Int) (i Int)) (!
   (= (iInv bits i) (and
     (<= (iLo bits) i)
     (< i (iHi bits))
   ))
   :pattern ((iInv bits i))
   :qid prelude_i_inv
   :skolemid skolem_prelude_i_inv
)))
(assert
 (forall ((i Int)) (!
   (= (charInv i) (or
     (and
      (<= 0 i)
      (<= i 55295)
     )
     (and
      (<= 57344 i)
      (<= i 1114111)
   )))
   :pattern ((charInv i))
   :qid prelude_char_inv
   :skolemid skolem_prelude_char_inv
)))
(assert
 (forall ((x Int)) (!
   (has_type (I x) INT)
   :pattern ((has_type (I x) INT))
   :qid prelude_has_type_int
   :skolemid skolem_prelude_has_type_int
)))
(assert
 (forall ((x Int)) (!
   (=>
    (<= 0 x)
    (has_type (I x) NAT)
   )
   :pattern ((has_type (I x) NAT))
   :qid prelude_has_type_nat
   :skolemid skolem_prelude_has_type_nat
)))
(assert
 (forall ((x Int)) (!
   (=>
    (uInv SZ x)
    (has_type (I x) USIZE)
   )
   :pattern ((has_type (I x) USIZE))
   :qid prelude_has_type_usize
   :skolemid skolem_prelude_has_type_usize
)))
(assert
 (forall ((x Int)) (!
   (=>
    (iInv SZ x)
    (has_type (I x) ISIZE)
   )
   :pattern ((has_type (I x) ISIZE))
   :qid prelude_has_type_isize
   :skolemid skolem_prelude_has_type_isize
)))
(assert
 (forall ((bits Int) (x Int)) (!
   (=>
    (uInv bits x)
    (has_type (I x) (UINT bits))
   )
   :pattern ((has_type (I x) (UINT bits)))
   :qid prelude_has_type_uint
   :skolemid skolem_prelude_has_type_uint
)))
(assert
 (forall ((bits Int) (x Int)) (!
   (=>
    (iInv bits x)
    (has_type (I x) (SINT bits))
   )
   :pattern ((has_type (I x) (SINT bits)))
   :qid prelude_has_type_sint
   :skolemid skolem_prelude_has_type_sint
)))
(assert
 (forall ((bits Int) (x Int)) (!
   (=>
    (uInv bits x)
    (has_type (I x) (FLOAT bits))
   )
   :pattern ((has_type (I x) (FLOAT bits)))
   :qid prelude_has_type_sint
   :skolemid skolem_prelude_has_type_sint
)))
(assert
 (forall ((x Int)) (!
   (=>
    (charInv x)
    (has_type (I x) CHAR)
   )
   :pattern ((has_type (I x) CHAR))
   :qid prelude_has_type_char
   :skolemid skolem_prelude_has_type_char
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x NAT)
    (<= 0 (%I x))
   )
   :pattern ((has_type x NAT))
   :qid prelude_unbox_int
   :skolemid skolem_prelude_unbox_int
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x USIZE)
    (uInv SZ (%I x))
   )
   :pattern ((has_type x USIZE))
   :qid prelude_unbox_usize
   :skolemid skolem_prelude_unbox_usize
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x ISIZE)
    (iInv SZ (%I x))
   )
   :pattern ((has_type x ISIZE))
   :qid prelude_unbox_isize
   :skolemid skolem_prelude_unbox_isize
)))
(assert
 (forall ((bits Int) (x Poly)) (!
   (=>
    (has_type x (UINT bits))
    (uInv bits (%I x))
   )
   :pattern ((has_type x (UINT bits)))
   :qid prelude_unbox_uint
   :skolemid skolem_prelude_unbox_uint
)))
(assert
 (forall ((bits Int) (x Poly)) (!
   (=>
    (has_type x (SINT bits))
    (iInv bits (%I x))
   )
   :pattern ((has_type x (SINT bits)))
   :qid prelude_unbox_sint
   :skolemid skolem_prelude_unbox_sint
)))
(assert
 (forall ((bits Int) (x Poly)) (!
   (=>
    (has_type x (FLOAT bits))
    (uInv bits (%I x))
   )
   :pattern ((has_type x (FLOAT bits)))
   :qid prelude_unbox_sint
   :skolemid skolem_prelude_unbox_sint
)))
(declare-fun Add (Int Int) Int)
(declare-fun Sub (Int Int) Int)
(declare-fun Mul (Int Int) Int)
(declare-fun EucDiv (Int Int) Int)
(declare-fun EucMod (Int Int) Int)
(declare-fun RAdd (Real Real) Real)
(declare-fun RSub (Real Real) Real)
(declare-fun RMul (Real Real) Real)
(declare-fun RDiv (Real Real) Real)
(assert
 (forall ((x Int) (y Int)) (!
   (= (Add x y) (+ x y))
   :pattern ((Add x y))
   :qid prelude_add
   :skolemid skolem_prelude_add
)))
(assert
 (forall ((x Int) (y Int)) (!
   (= (Sub x y) (- x y))
   :pattern ((Sub x y))
   :qid prelude_sub
   :skolemid skolem_prelude_sub
)))
(assert
 (forall ((x Int) (y Int)) (!
   (= (Mul x y) (* x y))
   :pattern ((Mul x y))
   :qid prelude_mul
   :skolemid skolem_prelude_mul
)))
(assert
 (forall ((x Int) (y Int)) (!
   (= (EucDiv x y) (div x y))
   :pattern ((EucDiv x y))
   :qid prelude_eucdiv
   :skolemid skolem_prelude_eucdiv
)))
(assert
 (forall ((x Int) (y Int)) (!
   (= (EucMod x y) (mod x y))
   :pattern ((EucMod x y))
   :qid prelude_eucmod
   :skolemid skolem_prelude_eucmod
)))
(assert
 (forall ((x Real) (y Real)) (!
   (= (RAdd x y) (+ x y))
   :pattern ((RAdd x y))
   :qid prelude_radd
   :skolemid skolem_prelude_radd
)))
(assert
 (forall ((x Real) (y Real)) (!
   (= (RSub x y) (- x y))
   :pattern ((RSub x y))
   :qid prelude_rsub
   :skolemid skolem_prelude_rsub
)))
(assert
 (forall ((x Real) (y Real)) (!
   (= (RMul x y) (* x y))
   :pattern ((RMul x y))
   :qid prelude_rmul
   :skolemid skolem_prelude_rmul
)))
(assert
 (forall ((x Real) (y Real)) (!
   (= (RDiv x y) (/ x y))
   :pattern ((RDiv x y))
   :qid prelude_rdiv
   :skolemid skolem_prelude_rdiv
)))
(assert
 (forall ((x Int) (y Int)) (!
   (=>
    (and
     (<= 0 x)
     (<= 0 y)
    )
    (<= 0 (Mul x y))
   )
   :pattern ((Mul x y))
   :qid prelude_mul_nats
   :skolemid skolem_prelude_mul_nats
)))
(assert
 (forall ((x Int) (y Int)) (!
   (=>
    (and
     (<= 0 x)
     (< 0 y)
    )
    (and
     (<= 0 (EucDiv x y))
     (<= (EucDiv x y) x)
   ))
   :pattern ((EucDiv x y))
   :qid prelude_div_unsigned_in_bounds
   :skolemid skolem_prelude_div_unsigned_in_bounds
)))
(assert
 (forall ((x Int) (y Int)) (!
   (=>
    (and
     (<= 0 x)
     (< 0 y)
    )
    (and
     (<= 0 (EucMod x y))
     (< (EucMod x y) y)
   ))
   :pattern ((EucMod x y))
   :qid prelude_mod_unsigned_in_bounds
   :skolemid skolem_prelude_mod_unsigned_in_bounds
)))
(declare-fun bitxor (Poly Poly) Int)
(declare-fun bitand (Poly Poly) Int)
(declare-fun bitor (Poly Poly) Int)
(declare-fun bitshr (Poly Poly) Int)
(declare-fun bitshl (Poly Poly) Int)
(declare-fun bitnot (Poly) Int)
(assert
 (forall ((x Poly) (y Poly) (bits Int)) (!
   (=>
    (and
     (uInv bits (%I x))
     (uInv bits (%I y))
    )
    (uInv bits (bitxor x y))
   )
   :pattern ((uClip bits (bitxor x y)))
   :qid prelude_bit_xor_u_inv
   :skolemid skolem_prelude_bit_xor_u_inv
)))
(assert
 (forall ((x Poly) (y Poly) (bits Int)) (!
   (=>
    (and
     (iInv bits (%I x))
     (iInv bits (%I y))
    )
    (iInv bits (bitxor x y))
   )
   :pattern ((iClip bits (bitxor x y)))
   :qid prelude_bit_xor_i_inv
   :skolemid skolem_prelude_bit_xor_i_inv
)))
(assert
 (forall ((x Poly) (y Poly) (bits Int)) (!
   (=>
    (and
     (uInv bits (%I x))
     (uInv bits (%I y))
    )
    (uInv bits (bitor x y))
   )
   :pattern ((uClip bits (bitor x y)))
   :qid prelude_bit_or_u_inv
   :skolemid skolem_prelude_bit_or_u_inv
)))
(assert
 (forall ((x Poly) (y Poly) (bits Int)) (!
   (=>
    (and
     (iInv bits (%I x))
     (iInv bits (%I y))
    )
    (iInv bits (bitor x y))
   )
   :pattern ((iClip bits (bitor x y)))
   :qid prelude_bit_or_i_inv
   :skolemid skolem_prelude_bit_or_i_inv
)))
(assert
 (forall ((x Poly) (y Poly) (bits Int)) (!
   (=>
    (and
     (uInv bits (%I x))
     (uInv bits (%I y))
    )
    (uInv bits (bitand x y))
   )
   :pattern ((uClip bits (bitand x y)))
   :qid prelude_bit_and_u_inv
   :skolemid skolem_prelude_bit_and_u_inv
)))
(assert
 (forall ((x Poly) (y Poly) (bits Int)) (!
   (=>
    (and
     (iInv bits (%I x))
     (iInv bits (%I y))
    )
    (iInv bits (bitand x y))
   )
   :pattern ((iClip bits (bitand x y)))
   :qid prelude_bit_and_i_inv
   :skolemid skolem_prelude_bit_and_i_inv
)))
(assert
 (forall ((x Poly) (y Poly) (bits Int)) (!
   (=>
    (and
     (uInv bits (%I x))
     (<= 0 (%I y))
    )
    (uInv bits (bitshr x y))
   )
   :pattern ((uClip bits (bitshr x y)))
   :qid prelude_bit_shr_u_inv
   :skolemid skolem_prelude_bit_shr_u_inv
)))
(assert
 (forall ((x Poly) (y Poly) (bits Int)) (!
   (=>
    (and
     (iInv bits (%I x))
     (<= 0 (%I y))
    )
    (iInv bits (bitshr x y))
   )
   :pattern ((iClip bits (bitshr x y)))
   :qid prelude_bit_shr_i_inv
   :skolemid skolem_prelude_bit_shr_i_inv
)))
(declare-fun singular_mod (Int Int) Int)
(assert
 (forall ((x Int) (y Int)) (!
   (=>
    (not (= y 0))
    (= (EucMod x y) (singular_mod x y))
   )
   :pattern ((singular_mod x y))
   :qid prelude_singularmod
   :skolemid skolem_prelude_singularmod
)))
(declare-fun has_resolved (Dcr Type Poly) Bool)
(declare-fun closure_req (Type Dcr Type Poly Poly) Bool)
(declare-fun closure_ens (Type Dcr Type Poly Poly Poly) Bool)
(declare-fun default_ens (Type Dcr Type Poly Poly Poly) Bool)
(declare-fun height (Poly) Height)
(declare-fun height_lt (Height Height) Bool)
(declare-fun fun_from_recursive_field (Poly) Poly)
(declare-fun check_decrease_int (Int Int Bool) Bool)
(assert
 (forall ((cur Int) (prev Int) (otherwise Bool)) (!
   (= (check_decrease_int cur prev otherwise) (or
     (and
      (<= 0 cur)
      (< cur prev)
     )
     (and
      (= cur prev)
      otherwise
   )))
   :pattern ((check_decrease_int cur prev otherwise))
   :qid prelude_check_decrease_int
   :skolemid skolem_prelude_check_decrease_int
)))
(declare-fun check_decrease_height (Poly Poly Bool) Bool)
(assert
 (forall ((cur Poly) (prev Poly) (otherwise Bool)) (!
   (= (check_decrease_height cur prev otherwise) (or
     (height_lt (height cur) (height prev))
     (and
      (= (height cur) (height prev))
      otherwise
   )))
   :pattern ((check_decrease_height cur prev otherwise))
   :qid prelude_check_decrease_height
   :skolemid skolem_prelude_check_decrease_height
)))
(assert
 (forall ((x Height) (y Height)) (!
   (= (height_lt x y) (and
     ((_ partial-order 0) x y)
     (not (= x y))
   ))
   :pattern ((height_lt x y))
   :qid prelude_height_lt
   :skolemid skolem_prelude_height_lt
)))
(declare-const fuel%vstd!std_specs.ops.impl&%67.obeys_rem_spec. FuelId)
(declare-const fuel%vstd!std_specs.ops.impl&%67.rem_req. FuelId)
(declare-const fuel%vstd!std_specs.ops.impl&%67.rem_spec. FuelId)
(declare-const fuel%vstd!std_specs.ops.impl&%65.obeys_rem_spec. FuelId)
(declare-const fuel%vstd!std_specs.ops.impl&%65.rem_req. FuelId)
(declare-const fuel%vstd!std_specs.ops.impl&%65.rem_spec. FuelId)
(declare-const fuel%vstd!std_specs.vec.axiom_spec_len. FuelId)
(declare-const fuel%vstd!std_specs.vec.axiom_vec_has_resolved. FuelId)
(declare-const fuel%vstd!seq.impl&%0.spec_index. FuelId)
(declare-const fuel%vstd!seq.impl&%0.spec_add. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_index_decreases. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_subrange_decreases. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_empty. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_new_len. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_new_index. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_push_len. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_push_index_same. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_push_index_different. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_ext_equal. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_ext_equal_deep. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_subrange_len. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_subrange_index. FuelId)
(declare-const fuel%vstd!seq.lemma_seq_two_subranges_index. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_add_len. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_add_index1. FuelId)
(declare-const fuel%vstd!seq.axiom_seq_add_index2. FuelId)
(declare-const fuel%vstd!seq_lib.impl&%0.map. FuelId)
(declare-const fuel%vstd!seq_lib.impl&%0.add_empty_left. FuelId)
(declare-const fuel%vstd!seq_lib.impl&%0.add_empty_right. FuelId)
(declare-const fuel%vstd!seq_lib.impl&%0.push_distributes_over_add. FuelId)
(declare-const fuel%vstd!view.impl&%0.view. FuelId)
(declare-const fuel%vstd!view.impl&%2.view. FuelId)
(declare-const fuel%vstd!view.impl&%4.view. FuelId)
(declare-const fuel%vstd!view.impl&%6.view. FuelId)
(declare-const fuel%vstd!view.impl&%12.view. FuelId)
(declare-const fuel%vstd!view.impl&%14.view. FuelId)
(declare-const fuel%vstd!view.impl&%26.view. FuelId)
(declare-const fuel%vstd!view.impl&%34.view. FuelId)
(declare-const fuel%vstd!view.impl&%44.view. FuelId)
(declare-const fuel%candidate!count_even. FuelId)
(declare-const fuel%candidate!count_odd. FuelId)
(declare-const fuel%candidate!spec_min. FuelId)
(declare-const fuel%candidate!even_indices. FuelId)
(declare-const fuel%candidate!odd_indices. FuelId)
(declare-const fuel%candidate!zip. FuelId)
(declare-const fuel%candidate!is_valid_matching. FuelId)
(declare-const fuel%candidate!witness_matching. FuelId)
(declare-const fuel%candidate!matching_upper_bound. FuelId)
(declare-const fuel%vstd!array.group_array_axioms. FuelId)
(declare-const fuel%vstd!function.group_function_axioms. FuelId)
(declare-const fuel%vstd!laws_cmp.group_laws_cmp. FuelId)
(declare-const fuel%vstd!laws_eq.bool_laws.group_laws_eq. FuelId)
(declare-const fuel%vstd!laws_eq.u8_laws.group_laws_eq. FuelId)
(declare-const fuel%vstd!laws_eq.i8_laws.group_laws_eq. FuelId)
(declare-const fuel%vstd!laws_eq.u16_laws.group_laws_eq. FuelId)
(declare-const fuel%vstd!laws_eq.i16_laws.group_laws_eq. FuelId)
(declare-const fuel%vstd!laws_eq.u32_laws.group_laws_eq. FuelId)
(declare-const fuel%vstd!laws_eq.i32_laws.group_laws_eq. FuelId)
(declare-const fuel%vstd!laws_eq.u64_laws.group_laws_eq. FuelId)
(declare-const fuel%vstd!laws_eq.i64_laws.group_laws_eq. FuelId)
(declare-const fuel%vstd!laws_eq.u128_laws.group_laws_eq. FuelId)
(declare-const fuel%vstd!laws_eq.i128_laws.group_laws_eq. FuelId)
(declare-const fuel%vstd!laws_eq.usize_laws.group_laws_eq. FuelId)
(declare-const fuel%vstd!laws_eq.isize_laws.group_laws_eq. FuelId)
(declare-const fuel%vstd!laws_eq.group_laws_eq. FuelId)
(declare-const fuel%vstd!layout.group_align_properties. FuelId)
(declare-const fuel%vstd!layout.group_layout_axioms. FuelId)
(declare-const fuel%vstd!map.group_map_axioms. FuelId)
(declare-const fuel%vstd!multiset.group_multiset_axioms. FuelId)
(declare-const fuel%vstd!raw_ptr.group_raw_ptr_axioms. FuelId)
(declare-const fuel%vstd!seq.group_seq_axioms. FuelId)
(declare-const fuel%vstd!seq_lib.group_filter_ensures. FuelId)
(declare-const fuel%vstd!seq_lib.group_seq_lib_default. FuelId)
(declare-const fuel%vstd!set.group_set_axioms. FuelId)
(declare-const fuel%vstd!set_lib.group_set_lib_default. FuelId)
(declare-const fuel%vstd!slice.group_slice_axioms. FuelId)
(declare-const fuel%vstd!string.group_string_axioms. FuelId)
(declare-const fuel%vstd!std_specs.bits.group_bits_axioms. FuelId)
(declare-const fuel%vstd!std_specs.control_flow.group_control_flow_axioms. FuelId)
(declare-const fuel%vstd!std_specs.manually_drop.group_manually_drop_axioms. FuelId)
(declare-const fuel%vstd!std_specs.hash.group_hash_axioms. FuelId)
(declare-const fuel%vstd!std_specs.range.group_range_axioms. FuelId)
(declare-const fuel%vstd!std_specs.slice.group_slice_axioms. FuelId)
(declare-const fuel%vstd!std_specs.vec.group_vec_axioms. FuelId)
(declare-const fuel%vstd!std_specs.vecdeque.group_vec_dequeue_axioms. FuelId)
(declare-const fuel%vstd!group_vstd_default. FuelId)
(assert
 (distinct fuel%vstd!std_specs.ops.impl&%67.obeys_rem_spec. fuel%vstd!std_specs.ops.impl&%67.rem_req.
  fuel%vstd!std_specs.ops.impl&%67.rem_spec. fuel%vstd!std_specs.ops.impl&%65.obeys_rem_spec.
  fuel%vstd!std_specs.ops.impl&%65.rem_req. fuel%vstd!std_specs.ops.impl&%65.rem_spec.
  fuel%vstd!std_specs.vec.axiom_spec_len. fuel%vstd!std_specs.vec.axiom_vec_has_resolved.
  fuel%vstd!seq.impl&%0.spec_index. fuel%vstd!seq.impl&%0.spec_add. fuel%vstd!seq.axiom_seq_index_decreases.
  fuel%vstd!seq.axiom_seq_subrange_decreases. fuel%vstd!seq.axiom_seq_empty. fuel%vstd!seq.axiom_seq_new_len.
  fuel%vstd!seq.axiom_seq_new_index. fuel%vstd!seq.axiom_seq_push_len. fuel%vstd!seq.axiom_seq_push_index_same.
  fuel%vstd!seq.axiom_seq_push_index_different. fuel%vstd!seq.axiom_seq_ext_equal.
  fuel%vstd!seq.axiom_seq_ext_equal_deep. fuel%vstd!seq.axiom_seq_subrange_len. fuel%vstd!seq.axiom_seq_subrange_index.
  fuel%vstd!seq.lemma_seq_two_subranges_index. fuel%vstd!seq.axiom_seq_add_len. fuel%vstd!seq.axiom_seq_add_index1.
  fuel%vstd!seq.axiom_seq_add_index2. fuel%vstd!seq_lib.impl&%0.map. fuel%vstd!seq_lib.impl&%0.add_empty_left.
  fuel%vstd!seq_lib.impl&%0.add_empty_right. fuel%vstd!seq_lib.impl&%0.push_distributes_over_add.
  fuel%vstd!view.impl&%0.view. fuel%vstd!view.impl&%2.view. fuel%vstd!view.impl&%4.view.
  fuel%vstd!view.impl&%6.view. fuel%vstd!view.impl&%12.view. fuel%vstd!view.impl&%14.view.
  fuel%vstd!view.impl&%26.view. fuel%vstd!view.impl&%34.view. fuel%vstd!view.impl&%44.view.
  fuel%candidate!count_even. fuel%candidate!count_odd. fuel%candidate!spec_min. fuel%candidate!even_indices.
  fuel%candidate!odd_indices. fuel%candidate!zip. fuel%candidate!is_valid_matching.
  fuel%candidate!witness_matching. fuel%candidate!matching_upper_bound. fuel%vstd!array.group_array_axioms.
  fuel%vstd!function.group_function_axioms. fuel%vstd!laws_cmp.group_laws_cmp. fuel%vstd!laws_eq.bool_laws.group_laws_eq.
  fuel%vstd!laws_eq.u8_laws.group_laws_eq. fuel%vstd!laws_eq.i8_laws.group_laws_eq.
  fuel%vstd!laws_eq.u16_laws.group_laws_eq. fuel%vstd!laws_eq.i16_laws.group_laws_eq.
  fuel%vstd!laws_eq.u32_laws.group_laws_eq. fuel%vstd!laws_eq.i32_laws.group_laws_eq.
  fuel%vstd!laws_eq.u64_laws.group_laws_eq. fuel%vstd!laws_eq.i64_laws.group_laws_eq.
  fuel%vstd!laws_eq.u128_laws.group_laws_eq. fuel%vstd!laws_eq.i128_laws.group_laws_eq.
  fuel%vstd!laws_eq.usize_laws.group_laws_eq. fuel%vstd!laws_eq.isize_laws.group_laws_eq.
  fuel%vstd!laws_eq.group_laws_eq. fuel%vstd!layout.group_align_properties. fuel%vstd!layout.group_layout_axioms.
  fuel%vstd!map.group_map_axioms. fuel%vstd!multiset.group_multiset_axioms. fuel%vstd!raw_ptr.group_raw_ptr_axioms.
  fuel%vstd!seq.group_seq_axioms. fuel%vstd!seq_lib.group_filter_ensures. fuel%vstd!seq_lib.group_seq_lib_default.
  fuel%vstd!set.group_set_axioms. fuel%vstd!set_lib.group_set_lib_default. fuel%vstd!slice.group_slice_axioms.
  fuel%vstd!string.group_string_axioms. fuel%vstd!std_specs.bits.group_bits_axioms.
  fuel%vstd!std_specs.control_flow.group_control_flow_axioms. fuel%vstd!std_specs.manually_drop.group_manually_drop_axioms.
  fuel%vstd!std_specs.hash.group_hash_axioms. fuel%vstd!std_specs.range.group_range_axioms.
  fuel%vstd!std_specs.slice.group_slice_axioms. fuel%vstd!std_specs.vec.group_vec_axioms.
  fuel%vstd!std_specs.vecdeque.group_vec_dequeue_axioms. fuel%vstd!group_vstd_default.
))
(assert
 (=>
  (fuel_bool_default fuel%vstd!laws_eq.group_laws_eq.)
  (and
   (fuel_bool_default fuel%vstd!laws_eq.bool_laws.group_laws_eq.)
   (fuel_bool_default fuel%vstd!laws_eq.u8_laws.group_laws_eq.)
   (fuel_bool_default fuel%vstd!laws_eq.i8_laws.group_laws_eq.)
   (fuel_bool_default fuel%vstd!laws_eq.u16_laws.group_laws_eq.)
   (fuel_bool_default fuel%vstd!laws_eq.i16_laws.group_laws_eq.)
   (fuel_bool_default fuel%vstd!laws_eq.u32_laws.group_laws_eq.)
   (fuel_bool_default fuel%vstd!laws_eq.i32_laws.group_laws_eq.)
   (fuel_bool_default fuel%vstd!laws_eq.u64_laws.group_laws_eq.)
   (fuel_bool_default fuel%vstd!laws_eq.i64_laws.group_laws_eq.)
   (fuel_bool_default fuel%vstd!laws_eq.u128_laws.group_laws_eq.)
   (fuel_bool_default fuel%vstd!laws_eq.i128_laws.group_laws_eq.)
   (fuel_bool_default fuel%vstd!laws_eq.usize_laws.group_laws_eq.)
   (fuel_bool_default fuel%vstd!laws_eq.isize_laws.group_laws_eq.)
)))
(assert
 (=>
  (fuel_bool_default fuel%vstd!layout.group_layout_axioms.)
  (fuel_bool_default fuel%vstd!layout.group_align_properties.)
))
(assert
 (=>
  (fuel_bool_default fuel%vstd!seq.group_seq_axioms.)
  (and
   (fuel_bool_default fuel%vstd!seq.axiom_seq_index_decreases.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_subrange_decreases.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_empty.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_new_len.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_new_index.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_push_len.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_push_index_same.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_push_index_different.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_ext_equal.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_ext_equal_deep.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_subrange_len.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_subrange_index.)
   (fuel_bool_default fuel%vstd!seq.lemma_seq_two_subranges_index.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_add_len.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_add_index1.)
   (fuel_bool_default fuel%vstd!seq.axiom_seq_add_index2.)
)))
(assert
 (=>
  (fuel_bool_default fuel%vstd!seq_lib.group_seq_lib_default.)
  (and
   (fuel_bool_default fuel%vstd!seq_lib.group_filter_ensures.)
   (fuel_bool_default fuel%vstd!seq_lib.impl&%0.add_empty_left.)
   (fuel_bool_default fuel%vstd!seq_lib.impl&%0.add_empty_right.)
   (fuel_bool_default fuel%vstd!seq_lib.impl&%0.push_distributes_over_add.)
)))
(assert
 (=>
  (fuel_bool_default fuel%vstd!std_specs.vec.group_vec_axioms.)
  (and
   (fuel_bool_default fuel%vstd!std_specs.vec.axiom_spec_len.)
   (fuel_bool_default fuel%vstd!std_specs.vec.axiom_vec_has_resolved.)
)))
(assert
 (fuel_bool_default fuel%vstd!group_vstd_default.)
)
(assert
 (=>
  (fuel_bool_default fuel%vstd!group_vstd_default.)
  (and
   (fuel_bool_default fuel%vstd!seq.group_seq_axioms.)
   (fuel_bool_default fuel%vstd!seq_lib.group_seq_lib_default.)
   (fuel_bool_default fuel%vstd!map.group_map_axioms.)
   (fuel_bool_default fuel%vstd!set.group_set_axioms.)
   (fuel_bool_default fuel%vstd!set_lib.group_set_lib_default.)
   (fuel_bool_default fuel%vstd!multiset.group_multiset_axioms.)
   (fuel_bool_default fuel%vstd!function.group_function_axioms.)
   (fuel_bool_default fuel%vstd!laws_eq.group_laws_eq.)
   (fuel_bool_default fuel%vstd!laws_cmp.group_laws_cmp.)
   (fuel_bool_default fuel%vstd!slice.group_slice_axioms.)
   (fuel_bool_default fuel%vstd!array.group_array_axioms.)
   (fuel_bool_default fuel%vstd!string.group_string_axioms.)
   (fuel_bool_default fuel%vstd!raw_ptr.group_raw_ptr_axioms.)
   (fuel_bool_default fuel%vstd!layout.group_layout_axioms.)
   (fuel_bool_default fuel%vstd!std_specs.range.group_range_axioms.)
   (fuel_bool_default fuel%vstd!std_specs.bits.group_bits_axioms.)
   (fuel_bool_default fuel%vstd!std_specs.control_flow.group_control_flow_axioms.)
   (fuel_bool_default fuel%vstd!std_specs.slice.group_slice_axioms.)
   (fuel_bool_default fuel%vstd!std_specs.manually_drop.group_manually_drop_axioms.)
   (fuel_bool_default fuel%vstd!std_specs.vec.group_vec_axioms.)
   (fuel_bool_default fuel%vstd!std_specs.vecdeque.group_vec_dequeue_axioms.)
   (fuel_bool_default fuel%vstd!std_specs.hash.group_hash_axioms.)
)))
(declare-fun tr_bound%vstd!view.View. (Dcr Type) Bool)
(declare-fun tr_bound%core!alloc.Allocator. (Dcr Type) Bool)
(declare-fun tr_bound%core!ops.arith.Rem. (Dcr Type Dcr Type) Bool)
(declare-fun tr_bound%vstd!std_specs.ops.RemSpec. (Dcr Type Dcr Type) Bool)
(declare-fun proj%%vstd!view.View./V (Dcr Type) Dcr)
(declare-fun proj%vstd!view.View./V (Dcr Type) Type)
(declare-fun proj%%core!ops.arith.Rem./Output (Dcr Type Dcr Type) Dcr)
(declare-fun proj%core!ops.arith.Rem./Output (Dcr Type Dcr Type) Type)
(declare-sort alloc!alloc.Global. 0)
(declare-sort alloc!vec.Vec<i64./alloc!alloc.Global.>. 0)
(declare-sort vstd!seq.Seq<int.>. 0)
(declare-sort vstd!seq.Seq<i64.>. 0)
(declare-sort vstd!seq.Seq<tuple%2<int./int.>.>. 0)
(declare-datatypes ((tuple%0. 0) (tuple%2. 0)) (((tuple%0./tuple%0)) ((tuple%2./tuple%2
    (tuple%2./tuple%2/?0 Poly) (tuple%2./tuple%2/?1 Poly)
))))
(declare-fun tuple%2./tuple%2/0 (tuple%2.) Poly)
(declare-fun tuple%2./tuple%2/1 (tuple%2.) Poly)
(declare-fun TYPE%fun%1. (Dcr Type Dcr Type) Type)
(declare-fun TYPE%fun%2. (Dcr Type Dcr Type Dcr Type) Type)
(declare-const TYPE%alloc!alloc.Global. Type)
(declare-fun TYPE%alloc!vec.Vec. (Dcr Type Dcr Type) Type)
(declare-fun TYPE%vstd!seq.Seq. (Dcr Type) Type)
(declare-fun TYPE%tuple%2. (Dcr Type Dcr Type) Type)
(declare-fun Poly%fun%1. (%%Function%%) Poly)
(declare-fun %Poly%fun%1. (Poly) %%Function%%)
(declare-fun Poly%fun%2. (%%Function%%) Poly)
(declare-fun %Poly%fun%2. (Poly) %%Function%%)
(declare-fun Poly%alloc!alloc.Global. (alloc!alloc.Global.) Poly)
(declare-fun %Poly%alloc!alloc.Global. (Poly) alloc!alloc.Global.)
(declare-fun Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. (alloc!vec.Vec<i64./alloc!alloc.Global.>.)
 Poly
)
(declare-fun %Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. (Poly) alloc!vec.Vec<i64./alloc!alloc.Global.>.)
(declare-fun Poly%vstd!seq.Seq<int.>. (vstd!seq.Seq<int.>.) Poly)
(declare-fun %Poly%vstd!seq.Seq<int.>. (Poly) vstd!seq.Seq<int.>.)
(declare-fun Poly%vstd!seq.Seq<i64.>. (vstd!seq.Seq<i64.>.) Poly)
(declare-fun %Poly%vstd!seq.Seq<i64.>. (Poly) vstd!seq.Seq<i64.>.)
(declare-fun Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (vstd!seq.Seq<tuple%2<int./int.>.>.)
 Poly
)
(declare-fun %Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (Poly) vstd!seq.Seq<tuple%2<int./int.>.>.)
(declare-fun Poly%tuple%0. (tuple%0.) Poly)
(declare-fun %Poly%tuple%0. (Poly) tuple%0.)
(declare-fun Poly%tuple%2. (tuple%2.) Poly)
(declare-fun %Poly%tuple%2. (Poly) tuple%2.)
(assert
 (forall ((x %%Function%%)) (!
   (= x (%Poly%fun%1. (Poly%fun%1. x)))
   :pattern ((Poly%fun%1. x))
   :qid internal_crate__fun__1_box_axiom_definition
   :skolemid skolem_internal_crate__fun__1_box_axiom_definition
)))
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (x Poly)) (!
   (=>
    (has_type x (TYPE%fun%1. T%0&. T%0& T%1&. T%1&))
    (= x (Poly%fun%1. (%Poly%fun%1. x)))
   )
   :pattern ((has_type x (TYPE%fun%1. T%0&. T%0& T%1&. T%1&)))
   :qid internal_crate__fun__1_unbox_axiom_definition
   :skolemid skolem_internal_crate__fun__1_unbox_axiom_definition
)))
(declare-fun %%apply%%0 (%%Function%% Poly) Poly)
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (x %%Function%%)) (!
   (=>
    (forall ((T%0 Poly)) (!
      (=>
       (has_type T%0 T%0&)
       (has_type (%%apply%%0 x T%0) T%1&)
      )
      :pattern ((has_type (%%apply%%0 x T%0) T%1&))
      :qid internal_crate__fun__1_constructor_inner_definition
      :skolemid skolem_internal_crate__fun__1_constructor_inner_definition
    ))
    (has_type (Poly%fun%1. (mk_fun x)) (TYPE%fun%1. T%0&. T%0& T%1&. T%1&))
   )
   :pattern ((has_type (Poly%fun%1. (mk_fun x)) (TYPE%fun%1. T%0&. T%0& T%1&. T%1&)))
   :qid internal_crate__fun__1_constructor_definition
   :skolemid skolem_internal_crate__fun__1_constructor_definition
)))
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (T%0 Poly) (x %%Function%%))
  (!
   (=>
    (and
     (has_type (Poly%fun%1. x) (TYPE%fun%1. T%0&. T%0& T%1&. T%1&))
     (has_type T%0 T%0&)
    )
    (has_type (%%apply%%0 x T%0) T%1&)
   )
   :pattern ((%%apply%%0 x T%0) (has_type (Poly%fun%1. x) (TYPE%fun%1. T%0&. T%0& T%1&.
      T%1&
   )))
   :qid internal_crate__fun__1_apply_definition
   :skolemid skolem_internal_crate__fun__1_apply_definition
)))
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (T%0 Poly) (x %%Function%%))
  (!
   (=>
    (and
     (has_type (Poly%fun%1. x) (TYPE%fun%1. T%0&. T%0& T%1&. T%1&))
     (has_type T%0 T%0&)
    )
    (height_lt (height (%%apply%%0 x T%0)) (height (fun_from_recursive_field (Poly%fun%1.
        (mk_fun x)
   )))))
   :pattern ((height (%%apply%%0 x T%0)) (has_type (Poly%fun%1. x) (TYPE%fun%1. T%0&. T%0&
      T%1&. T%1&
   )))
   :qid internal_crate__fun__1_height_apply_definition
   :skolemid skolem_internal_crate__fun__1_height_apply_definition
)))
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (deep Bool) (x Poly) (y Poly))
  (!
   (=>
    (and
     (has_type x (TYPE%fun%1. T%0&. T%0& T%1&. T%1&))
     (has_type y (TYPE%fun%1. T%0&. T%0& T%1&. T%1&))
     (forall ((T%0 Poly)) (!
       (=>
        (has_type T%0 T%0&)
        (ext_eq deep T%1& (%%apply%%0 (%Poly%fun%1. x) T%0) (%%apply%%0 (%Poly%fun%1. y) T%0))
       )
       :pattern ((ext_eq deep T%1& (%%apply%%0 (%Poly%fun%1. x) T%0) (%%apply%%0 (%Poly%fun%1.
           y
          ) T%0
       )))
       :qid internal_crate__fun__1_inner_ext_equal_definition
       :skolemid skolem_internal_crate__fun__1_inner_ext_equal_definition
    )))
    (ext_eq deep (TYPE%fun%1. T%0&. T%0& T%1&. T%1&) x y)
   )
   :pattern ((ext_eq deep (TYPE%fun%1. T%0&. T%0& T%1&. T%1&) x y))
   :qid internal_crate__fun__1_ext_equal_definition
   :skolemid skolem_internal_crate__fun__1_ext_equal_definition
)))
(assert
 (forall ((x %%Function%%)) (!
   (= x (%Poly%fun%2. (Poly%fun%2. x)))
   :pattern ((Poly%fun%2. x))
   :qid internal_crate__fun__2_box_axiom_definition
   :skolemid skolem_internal_crate__fun__2_box_axiom_definition
)))
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (T%2&. Dcr) (T%2& Type) (x
    Poly
   )
  ) (!
   (=>
    (has_type x (TYPE%fun%2. T%0&. T%0& T%1&. T%1& T%2&. T%2&))
    (= x (Poly%fun%2. (%Poly%fun%2. x)))
   )
   :pattern ((has_type x (TYPE%fun%2. T%0&. T%0& T%1&. T%1& T%2&. T%2&)))
   :qid internal_crate__fun__2_unbox_axiom_definition
   :skolemid skolem_internal_crate__fun__2_unbox_axiom_definition
)))
(declare-fun %%apply%%1 (%%Function%% Poly Poly) Poly)
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (T%2&. Dcr) (T%2& Type) (x
    %%Function%%
   )
  ) (!
   (=>
    (forall ((T%0 Poly) (T%1 Poly)) (!
      (=>
       (and
        (has_type T%0 T%0&)
        (has_type T%1 T%1&)
       )
       (has_type (%%apply%%1 x T%0 T%1) T%2&)
      )
      :pattern ((has_type (%%apply%%1 x T%0 T%1) T%2&))
      :qid internal_crate__fun__2_constructor_inner_definition
      :skolemid skolem_internal_crate__fun__2_constructor_inner_definition
    ))
    (has_type (Poly%fun%2. (mk_fun x)) (TYPE%fun%2. T%0&. T%0& T%1&. T%1& T%2&. T%2&))
   )
   :pattern ((has_type (Poly%fun%2. (mk_fun x)) (TYPE%fun%2. T%0&. T%0& T%1&. T%1& T%2&.
      T%2&
   )))
   :qid internal_crate__fun__2_constructor_definition
   :skolemid skolem_internal_crate__fun__2_constructor_definition
)))
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (T%2&. Dcr) (T%2& Type) (T%0
    Poly
   ) (T%1 Poly) (x %%Function%%)
  ) (!
   (=>
    (and
     (has_type (Poly%fun%2. x) (TYPE%fun%2. T%0&. T%0& T%1&. T%1& T%2&. T%2&))
     (has_type T%0 T%0&)
     (has_type T%1 T%1&)
    )
    (has_type (%%apply%%1 x T%0 T%1) T%2&)
   )
   :pattern ((%%apply%%1 x T%0 T%1) (has_type (Poly%fun%2. x) (TYPE%fun%2. T%0&. T%0& T%1&.
      T%1& T%2&. T%2&
   )))
   :qid internal_crate__fun__2_apply_definition
   :skolemid skolem_internal_crate__fun__2_apply_definition
)))
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (T%2&. Dcr) (T%2& Type) (T%0
    Poly
   ) (T%1 Poly) (x %%Function%%)
  ) (!
   (=>
    (and
     (has_type (Poly%fun%2. x) (TYPE%fun%2. T%0&. T%0& T%1&. T%1& T%2&. T%2&))
     (has_type T%0 T%0&)
     (has_type T%1 T%1&)
    )
    (height_lt (height (%%apply%%1 x T%0 T%1)) (height (fun_from_recursive_field (Poly%fun%2.
        (mk_fun x)
   )))))
   :pattern ((height (%%apply%%1 x T%0 T%1)) (has_type (Poly%fun%2. x) (TYPE%fun%2. T%0&.
      T%0& T%1&. T%1& T%2&. T%2&
   )))
   :qid internal_crate__fun__2_height_apply_definition
   :skolemid skolem_internal_crate__fun__2_height_apply_definition
)))
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (T%2&. Dcr) (T%2& Type) (deep
    Bool
   ) (x Poly) (y Poly)
  ) (!
   (=>
    (and
     (has_type x (TYPE%fun%2. T%0&. T%0& T%1&. T%1& T%2&. T%2&))
     (has_type y (TYPE%fun%2. T%0&. T%0& T%1&. T%1& T%2&. T%2&))
     (forall ((T%0 Poly) (T%1 Poly)) (!
       (=>
        (and
         (has_type T%0 T%0&)
         (has_type T%1 T%1&)
        )
        (ext_eq deep T%2& (%%apply%%1 (%Poly%fun%2. x) T%0 T%1) (%%apply%%1 (%Poly%fun%2. y)
          T%0 T%1
       )))
       :pattern ((ext_eq deep T%2& (%%apply%%1 (%Poly%fun%2. x) T%0 T%1) (%%apply%%1 (%Poly%fun%2.
           y
          ) T%0 T%1
       )))
       :qid internal_crate__fun__2_inner_ext_equal_definition
       :skolemid skolem_internal_crate__fun__2_inner_ext_equal_definition
    )))
    (ext_eq deep (TYPE%fun%2. T%0&. T%0& T%1&. T%1& T%2&. T%2&) x y)
   )
   :pattern ((ext_eq deep (TYPE%fun%2. T%0&. T%0& T%1&. T%1& T%2&. T%2&) x y))
   :qid internal_crate__fun__2_ext_equal_definition
   :skolemid skolem_internal_crate__fun__2_ext_equal_definition
)))
(assert
 (forall ((x alloc!alloc.Global.)) (!
   (= x (%Poly%alloc!alloc.Global. (Poly%alloc!alloc.Global. x)))
   :pattern ((Poly%alloc!alloc.Global. x))
   :qid internal_alloc__alloc__Global_box_axiom_definition
   :skolemid skolem_internal_alloc__alloc__Global_box_axiom_definition
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x TYPE%alloc!alloc.Global.)
    (= x (Poly%alloc!alloc.Global. (%Poly%alloc!alloc.Global. x)))
   )
   :pattern ((has_type x TYPE%alloc!alloc.Global.))
   :qid internal_alloc__alloc__Global_unbox_axiom_definition
   :skolemid skolem_internal_alloc__alloc__Global_unbox_axiom_definition
)))
(assert
 (forall ((x alloc!alloc.Global.)) (!
   (has_type (Poly%alloc!alloc.Global. x) TYPE%alloc!alloc.Global.)
   :pattern ((has_type (Poly%alloc!alloc.Global. x) TYPE%alloc!alloc.Global.))
   :qid internal_alloc__alloc__Global_has_type_always_definition
   :skolemid skolem_internal_alloc__alloc__Global_has_type_always_definition
)))
(assert
 (forall ((x alloc!vec.Vec<i64./alloc!alloc.Global.>.)) (!
   (= x (%Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>.
      x
   )))
   :pattern ((Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. x))
   :qid internal_alloc__vec__Vec<i64./alloc!alloc.Global.>_box_axiom_definition
   :skolemid skolem_internal_alloc__vec__Vec<i64./alloc!alloc.Global.>_box_axiom_definition
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x (TYPE%alloc!vec.Vec. $ (SINT 64) $ TYPE%alloc!alloc.Global.))
    (= x (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. (%Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>.
       x
   ))))
   :pattern ((has_type x (TYPE%alloc!vec.Vec. $ (SINT 64) $ TYPE%alloc!alloc.Global.)))
   :qid internal_alloc__vec__Vec<i64./alloc!alloc.Global.>_unbox_axiom_definition
   :skolemid skolem_internal_alloc__vec__Vec<i64./alloc!alloc.Global.>_unbox_axiom_definition
)))
(assert
 (forall ((x alloc!vec.Vec<i64./alloc!alloc.Global.>.)) (!
   (has_type (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. x) (TYPE%alloc!vec.Vec. $
     (SINT 64) $ TYPE%alloc!alloc.Global.
   ))
   :pattern ((has_type (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. x) (TYPE%alloc!vec.Vec.
      $ (SINT 64) $ TYPE%alloc!alloc.Global.
   )))
   :qid internal_alloc__vec__Vec<i64./alloc!alloc.Global.>_has_type_always_definition
   :skolemid skolem_internal_alloc__vec__Vec<i64./alloc!alloc.Global.>_has_type_always_definition
)))
(assert
 (forall ((x vstd!seq.Seq<int.>.)) (!
   (= x (%Poly%vstd!seq.Seq<int.>. (Poly%vstd!seq.Seq<int.>. x)))
   :pattern ((Poly%vstd!seq.Seq<int.>. x))
   :qid internal_vstd__seq__Seq<int.>_box_axiom_definition
   :skolemid skolem_internal_vstd__seq__Seq<int.>_box_axiom_definition
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x (TYPE%vstd!seq.Seq. $ INT))
    (= x (Poly%vstd!seq.Seq<int.>. (%Poly%vstd!seq.Seq<int.>. x)))
   )
   :pattern ((has_type x (TYPE%vstd!seq.Seq. $ INT)))
   :qid internal_vstd__seq__Seq<int.>_unbox_axiom_definition
   :skolemid skolem_internal_vstd__seq__Seq<int.>_unbox_axiom_definition
)))
(assert
 (forall ((x vstd!seq.Seq<int.>.)) (!
   (has_type (Poly%vstd!seq.Seq<int.>. x) (TYPE%vstd!seq.Seq. $ INT))
   :pattern ((has_type (Poly%vstd!seq.Seq<int.>. x) (TYPE%vstd!seq.Seq. $ INT)))
   :qid internal_vstd__seq__Seq<int.>_has_type_always_definition
   :skolemid skolem_internal_vstd__seq__Seq<int.>_has_type_always_definition
)))
(assert
 (forall ((x vstd!seq.Seq<i64.>.)) (!
   (= x (%Poly%vstd!seq.Seq<i64.>. (Poly%vstd!seq.Seq<i64.>. x)))
   :pattern ((Poly%vstd!seq.Seq<i64.>. x))
   :qid internal_vstd__seq__Seq<i64.>_box_axiom_definition
   :skolemid skolem_internal_vstd__seq__Seq<i64.>_box_axiom_definition
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x (TYPE%vstd!seq.Seq. $ (SINT 64)))
    (= x (Poly%vstd!seq.Seq<i64.>. (%Poly%vstd!seq.Seq<i64.>. x)))
   )
   :pattern ((has_type x (TYPE%vstd!seq.Seq. $ (SINT 64))))
   :qid internal_vstd__seq__Seq<i64.>_unbox_axiom_definition
   :skolemid skolem_internal_vstd__seq__Seq<i64.>_unbox_axiom_definition
)))
(assert
 (forall ((x vstd!seq.Seq<i64.>.)) (!
   (has_type (Poly%vstd!seq.Seq<i64.>. x) (TYPE%vstd!seq.Seq. $ (SINT 64)))
   :pattern ((has_type (Poly%vstd!seq.Seq<i64.>. x) (TYPE%vstd!seq.Seq. $ (SINT 64))))
   :qid internal_vstd__seq__Seq<i64.>_has_type_always_definition
   :skolemid skolem_internal_vstd__seq__Seq<i64.>_has_type_always_definition
)))
(assert
 (forall ((x vstd!seq.Seq<tuple%2<int./int.>.>.)) (!
   (= x (%Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
      x
   )))
   :pattern ((Poly%vstd!seq.Seq<tuple%2<int./int.>.>. x))
   :qid internal_vstd__seq__Seq<tuple__2<int./int.>.>_box_axiom_definition
   :skolemid skolem_internal_vstd__seq__Seq<tuple__2<int./int.>.>_box_axiom_definition
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x (TYPE%vstd!seq.Seq. (DST $) (TYPE%tuple%2. $ INT $ INT)))
    (= x (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (%Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
       x
   ))))
   :pattern ((has_type x (TYPE%vstd!seq.Seq. (DST $) (TYPE%tuple%2. $ INT $ INT))))
   :qid internal_vstd__seq__Seq<tuple__2<int./int.>.>_unbox_axiom_definition
   :skolemid skolem_internal_vstd__seq__Seq<tuple__2<int./int.>.>_unbox_axiom_definition
)))
(assert
 (forall ((x vstd!seq.Seq<tuple%2<int./int.>.>.)) (!
   (has_type (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. x) (TYPE%vstd!seq.Seq. (DST $) (
      TYPE%tuple%2. $ INT $ INT
   )))
   :pattern ((has_type (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. x) (TYPE%vstd!seq.Seq.
      (DST $) (TYPE%tuple%2. $ INT $ INT)
   )))
   :qid internal_vstd__seq__Seq<tuple__2<int./int.>.>_has_type_always_definition
   :skolemid skolem_internal_vstd__seq__Seq<tuple__2<int./int.>.>_has_type_always_definition
)))
(assert
 (forall ((x tuple%0.)) (!
   (= x (%Poly%tuple%0. (Poly%tuple%0. x)))
   :pattern ((Poly%tuple%0. x))
   :qid internal_crate__tuple__0_box_axiom_definition
   :skolemid skolem_internal_crate__tuple__0_box_axiom_definition
)))
(assert
 (forall ((x Poly)) (!
   (=>
    (has_type x TYPE%tuple%0.)
    (= x (Poly%tuple%0. (%Poly%tuple%0. x)))
   )
   :pattern ((has_type x TYPE%tuple%0.))
   :qid internal_crate__tuple__0_unbox_axiom_definition
   :skolemid skolem_internal_crate__tuple__0_unbox_axiom_definition
)))
(assert
 (forall ((x tuple%0.)) (!
   (has_type (Poly%tuple%0. x) TYPE%tuple%0.)
   :pattern ((has_type (Poly%tuple%0. x) TYPE%tuple%0.))
   :qid internal_crate__tuple__0_has_type_always_definition
   :skolemid skolem_internal_crate__tuple__0_has_type_always_definition
)))
(assert
 (forall ((x tuple%2.)) (!
   (= x (%Poly%tuple%2. (Poly%tuple%2. x)))
   :pattern ((Poly%tuple%2. x))
   :qid internal_crate__tuple__2_box_axiom_definition
   :skolemid skolem_internal_crate__tuple__2_box_axiom_definition
)))
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (x Poly)) (!
   (=>
    (has_type x (TYPE%tuple%2. T%0&. T%0& T%1&. T%1&))
    (= x (Poly%tuple%2. (%Poly%tuple%2. x)))
   )
   :pattern ((has_type x (TYPE%tuple%2. T%0&. T%0& T%1&. T%1&)))
   :qid internal_crate__tuple__2_unbox_axiom_definition
   :skolemid skolem_internal_crate__tuple__2_unbox_axiom_definition
)))
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (_0! Poly) (_1! Poly)) (!
   (=>
    (and
     (has_type _0! T%0&)
     (has_type _1! T%1&)
    )
    (has_type (Poly%tuple%2. (tuple%2./tuple%2 _0! _1!)) (TYPE%tuple%2. T%0&. T%0& T%1&.
      T%1&
   )))
   :pattern ((has_type (Poly%tuple%2. (tuple%2./tuple%2 _0! _1!)) (TYPE%tuple%2. T%0&.
      T%0& T%1&. T%1&
   )))
   :qid internal_tuple__2./tuple__2_constructor_definition
   :skolemid skolem_internal_tuple__2./tuple__2_constructor_definition
)))
(assert
 (forall ((x tuple%2.)) (!
   (= (tuple%2./tuple%2/0 x) (tuple%2./tuple%2/?0 x))
   :pattern ((tuple%2./tuple%2/0 x))
   :qid internal_tuple__2./tuple__2/0_accessor_definition
   :skolemid skolem_internal_tuple__2./tuple__2/0_accessor_definition
)))
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (x Poly)) (!
   (=>
    (has_type x (TYPE%tuple%2. T%0&. T%0& T%1&. T%1&))
    (has_type (tuple%2./tuple%2/0 (%Poly%tuple%2. x)) T%0&)
   )
   :pattern ((tuple%2./tuple%2/0 (%Poly%tuple%2. x)) (has_type x (TYPE%tuple%2. T%0&. T%0&
      T%1&. T%1&
   )))
   :qid internal_tuple__2./tuple__2/0_invariant_definition
   :skolemid skolem_internal_tuple__2./tuple__2/0_invariant_definition
)))
(assert
 (forall ((x tuple%2.)) (!
   (= (tuple%2./tuple%2/1 x) (tuple%2./tuple%2/?1 x))
   :pattern ((tuple%2./tuple%2/1 x))
   :qid internal_tuple__2./tuple__2/1_accessor_definition
   :skolemid skolem_internal_tuple__2./tuple__2/1_accessor_definition
)))
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (x Poly)) (!
   (=>
    (has_type x (TYPE%tuple%2. T%0&. T%0& T%1&. T%1&))
    (has_type (tuple%2./tuple%2/1 (%Poly%tuple%2. x)) T%1&)
   )
   :pattern ((tuple%2./tuple%2/1 (%Poly%tuple%2. x)) (has_type x (TYPE%tuple%2. T%0&. T%0&
      T%1&. T%1&
   )))
   :qid internal_tuple__2./tuple__2/1_invariant_definition
   :skolemid skolem_internal_tuple__2./tuple__2/1_invariant_definition
)))
(assert
 (forall ((x tuple%2.)) (!
   (=>
    (is-tuple%2./tuple%2 x)
    (height_lt (height (tuple%2./tuple%2/0 x)) (height (Poly%tuple%2. x)))
   )
   :pattern ((height (tuple%2./tuple%2/0 x)))
   :qid prelude_datatype_height_tuple%2./tuple%2/0
   :skolemid skolem_prelude_datatype_height_tuple%2./tuple%2/0
)))
(assert
 (forall ((x tuple%2.)) (!
   (=>
    (is-tuple%2./tuple%2 x)
    (height_lt (height (tuple%2./tuple%2/1 x)) (height (Poly%tuple%2. x)))
   )
   :pattern ((height (tuple%2./tuple%2/1 x)))
   :qid prelude_datatype_height_tuple%2./tuple%2/1
   :skolemid skolem_prelude_datatype_height_tuple%2./tuple%2/1
)))
(assert
 (forall ((T%0&. Dcr) (T%0& Type) (T%1&. Dcr) (T%1& Type) (deep Bool) (x Poly) (y Poly))
  (!
   (=>
    (and
     (has_type x (TYPE%tuple%2. T%0&. T%0& T%1&. T%1&))
     (has_type y (TYPE%tuple%2. T%0&. T%0& T%1&. T%1&))
     (ext_eq deep T%0& (tuple%2./tuple%2/0 (%Poly%tuple%2. x)) (tuple%2./tuple%2/0 (%Poly%tuple%2.
        y
     )))
     (ext_eq deep T%1& (tuple%2./tuple%2/1 (%Poly%tuple%2. x)) (tuple%2./tuple%2/1 (%Poly%tuple%2.
        y
    ))))
    (ext_eq deep (TYPE%tuple%2. T%0&. T%0& T%1&. T%1&) x y)
   )
   :pattern ((ext_eq deep (TYPE%tuple%2. T%0&. T%0& T%1&. T%1&) x y))
   :qid internal_tuple__2./tuple__2_ext_equal_definition
   :skolemid skolem_internal_tuple__2./tuple__2_ext_equal_definition
)))
(assert
 (forall ((Self%&. Dcr) (Self%& Type)) (!
   (=>
    (tr_bound%vstd!view.View. Self%&. Self%&)
    (sized (proj%%vstd!view.View./V Self%&. Self%&))
   )
   :pattern ((tr_bound%vstd!view.View. Self%&. Self%&))
   :qid internal_vstd__view__View_trait_type_bounds_definition
   :skolemid skolem_internal_vstd__view__View_trait_type_bounds_definition
)))
(assert
 (forall ((Self%&. Dcr) (Self%& Type)) (!
   true
   :pattern ((tr_bound%core!alloc.Allocator. Self%&. Self%&))
   :qid internal_core__alloc__Allocator_trait_type_bounds_definition
   :skolemid skolem_internal_core__alloc__Allocator_trait_type_bounds_definition
)))
(assert
 (forall ((Self%&. Dcr) (Self%& Type) (Rhs&. Dcr) (Rhs& Type)) (!
   (=>
    (tr_bound%core!ops.arith.Rem. Self%&. Self%& Rhs&. Rhs&)
    (and
     (sized Rhs&.)
     (sized (proj%%core!ops.arith.Rem./Output Self%&. Self%& Rhs&. Rhs&))
   ))
   :pattern ((tr_bound%core!ops.arith.Rem. Self%&. Self%& Rhs&. Rhs&))
   :qid internal_core__ops__arith__Rem_trait_type_bounds_definition
   :skolemid skolem_internal_core__ops__arith__Rem_trait_type_bounds_definition
)))
(assert
 (forall ((Self%&. Dcr) (Self%& Type) (Rhs&. Dcr) (Rhs& Type)) (!
   (=>
    (tr_bound%vstd!std_specs.ops.RemSpec. Self%&. Self%& Rhs&. Rhs&)
    (and
     (tr_bound%core!ops.arith.Rem. Self%&. Self%& Rhs&. Rhs&)
     (sized Rhs&.)
   ))
   :pattern ((tr_bound%vstd!std_specs.ops.RemSpec. Self%&. Self%& Rhs&. Rhs&))
   :qid internal_vstd__std_specs__ops__RemSpec_trait_type_bounds_definition
   :skolemid skolem_internal_vstd__std_specs__ops__RemSpec_trait_type_bounds_definition
)))
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (= (proj%%vstd!view.View./V (REF A&.) A&) (proj%%vstd!view.View./V A&. A&))
   :pattern ((proj%%vstd!view.View./V (REF A&.) A&))
   :qid internal_proj____vstd!view.View./V_assoc_type_impl_true_definition
   :skolemid skolem_internal_proj____vstd!view.View./V_assoc_type_impl_true_definition
)))
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (= (proj%vstd!view.View./V (REF A&.) A&) (proj%vstd!view.View./V A&. A&))
   :pattern ((proj%vstd!view.View./V (REF A&.) A&))
   :qid internal_proj__vstd!view.View./V_assoc_type_impl_false_definition
   :skolemid skolem_internal_proj__vstd!view.View./V_assoc_type_impl_false_definition
)))
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (= (proj%%vstd!view.View./V (BOX $ TYPE%alloc!alloc.Global. A&.) A&) (proj%%vstd!view.View./V
     A&. A&
   ))
   :pattern ((proj%%vstd!view.View./V (BOX $ TYPE%alloc!alloc.Global. A&.) A&))
   :qid internal_proj____vstd!view.View./V_assoc_type_impl_true_definition
   :skolemid skolem_internal_proj____vstd!view.View./V_assoc_type_impl_true_definition
)))
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (= (proj%vstd!view.View./V (BOX $ TYPE%alloc!alloc.Global. A&.) A&) (proj%vstd!view.View./V
     A&. A&
   ))
   :pattern ((proj%vstd!view.View./V (BOX $ TYPE%alloc!alloc.Global. A&.) A&))
   :qid internal_proj__vstd!view.View./V_assoc_type_impl_false_definition
   :skolemid skolem_internal_proj__vstd!view.View./V_assoc_type_impl_false_definition
)))
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (= (proj%%vstd!view.View./V (RC $ TYPE%alloc!alloc.Global. A&.) A&) (proj%%vstd!view.View./V
     A&. A&
   ))
   :pattern ((proj%%vstd!view.View./V (RC $ TYPE%alloc!alloc.Global. A&.) A&))
   :qid internal_proj____vstd!view.View./V_assoc_type_impl_true_definition
   :skolemid skolem_internal_proj____vstd!view.View./V_assoc_type_impl_true_definition
)))
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (= (proj%vstd!view.View./V (RC $ TYPE%alloc!alloc.Global. A&.) A&) (proj%vstd!view.View./V
     A&. A&
   ))
   :pattern ((proj%vstd!view.View./V (RC $ TYPE%alloc!alloc.Global. A&.) A&))
   :qid internal_proj__vstd!view.View./V_assoc_type_impl_false_definition
   :skolemid skolem_internal_proj__vstd!view.View./V_assoc_type_impl_false_definition
)))
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (= (proj%%vstd!view.View./V (ARC $ TYPE%alloc!alloc.Global. A&.) A&) (proj%%vstd!view.View./V
     A&. A&
   ))
   :pattern ((proj%%vstd!view.View./V (ARC $ TYPE%alloc!alloc.Global. A&.) A&))
   :qid internal_proj____vstd!view.View./V_assoc_type_impl_true_definition
   :skolemid skolem_internal_proj____vstd!view.View./V_assoc_type_impl_true_definition
)))
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (= (proj%vstd!view.View./V (ARC $ TYPE%alloc!alloc.Global. A&.) A&) (proj%vstd!view.View./V
     A&. A&
   ))
   :pattern ((proj%vstd!view.View./V (ARC $ TYPE%alloc!alloc.Global. A&.) A&))
   :qid internal_proj__vstd!view.View./V_assoc_type_impl_false_definition
   :skolemid skolem_internal_proj__vstd!view.View./V_assoc_type_impl_false_definition
)))
(assert
 (forall ((T&. Dcr) (T& Type) (A&. Dcr) (A& Type)) (!
   (= (proj%%vstd!view.View./V $ (TYPE%alloc!vec.Vec. T&. T& A&. A&)) $)
   :pattern ((proj%%vstd!view.View./V $ (TYPE%alloc!vec.Vec. T&. T& A&. A&)))
   :qid internal_proj____vstd!view.View./V_assoc_type_impl_true_definition
   :skolemid skolem_internal_proj____vstd!view.View./V_assoc_type_impl_true_definition
)))
(assert
 (forall ((T&. Dcr) (T& Type) (A&. Dcr) (A& Type)) (!
   (= (proj%vstd!view.View./V $ (TYPE%alloc!vec.Vec. T&. T& A&. A&)) (TYPE%vstd!seq.Seq.
     T&. T&
   ))
   :pattern ((proj%vstd!view.View./V $ (TYPE%alloc!vec.Vec. T&. T& A&. A&)))
   :qid internal_proj__vstd!view.View./V_assoc_type_impl_false_definition
   :skolemid skolem_internal_proj__vstd!view.View./V_assoc_type_impl_false_definition
)))
(assert
 (= (proj%%vstd!view.View./V $ TYPE%tuple%0.) $)
)
(assert
 (= (proj%vstd!view.View./V $ TYPE%tuple%0.) TYPE%tuple%0.)
)
(assert
 (= (proj%%vstd!view.View./V $ BOOL) $)
)
(assert
 (= (proj%vstd!view.View./V $ BOOL) BOOL)
)
(assert
 (= (proj%%vstd!view.View./V $ USIZE) $)
)
(assert
 (= (proj%vstd!view.View./V $ USIZE) USIZE)
)
(assert
 (= (proj%%vstd!view.View./V $ (SINT 64)) $)
)
(assert
 (= (proj%vstd!view.View./V $ (SINT 64)) (SINT 64))
)
(assert
 (forall ((A0&. Dcr) (A0& Type) (A1&. Dcr) (A1& Type)) (!
   (= (proj%%vstd!view.View./V (DST A1&.) (TYPE%tuple%2. A0&. A0& A1&. A1&)) (DST (proj%%vstd!view.View./V
      A1&. A1&
   )))
   :pattern ((proj%%vstd!view.View./V (DST A1&.) (TYPE%tuple%2. A0&. A0& A1&. A1&)))
   :qid internal_proj____vstd!view.View./V_assoc_type_impl_true_definition
   :skolemid skolem_internal_proj____vstd!view.View./V_assoc_type_impl_true_definition
)))
(assert
 (forall ((A0&. Dcr) (A0& Type) (A1&. Dcr) (A1& Type)) (!
   (= (proj%vstd!view.View./V (DST A1&.) (TYPE%tuple%2. A0&. A0& A1&. A1&)) (TYPE%tuple%2.
     (proj%%vstd!view.View./V A0&. A0&) (proj%vstd!view.View./V A0&. A0&) (proj%%vstd!view.View./V
      A1&. A1&
     ) (proj%vstd!view.View./V A1&. A1&)
   ))
   :pattern ((proj%vstd!view.View./V (DST A1&.) (TYPE%tuple%2. A0&. A0& A1&. A1&)))
   :qid internal_proj__vstd!view.View./V_assoc_type_impl_false_definition
   :skolemid skolem_internal_proj__vstd!view.View./V_assoc_type_impl_false_definition
)))
(assert
 (= (proj%%core!ops.arith.Rem./Output $ USIZE $ USIZE) $)
)
(assert
 (= (proj%core!ops.arith.Rem./Output $ USIZE $ USIZE) USIZE)
)
(assert
 (= (proj%%core!ops.arith.Rem./Output $ USIZE (REF $) USIZE) $)
)
(assert
 (= (proj%core!ops.arith.Rem./Output $ USIZE (REF $) USIZE) USIZE)
)
(assert
 (= (proj%%core!ops.arith.Rem./Output (REF $) USIZE $ USIZE) $)
)
(assert
 (= (proj%core!ops.arith.Rem./Output (REF $) USIZE $ USIZE) USIZE)
)
(assert
 (= (proj%%core!ops.arith.Rem./Output (REF $) USIZE (REF $) USIZE) $)
)
(assert
 (= (proj%core!ops.arith.Rem./Output (REF $) USIZE (REF $) USIZE) USIZE)
)
(assert
 (= (proj%%core!ops.arith.Rem./Output (REF $) (SINT 64) $ (SINT 64)) $)
)
(assert
 (= (proj%core!ops.arith.Rem./Output (REF $) (SINT 64) $ (SINT 64)) (SINT 64))
)
(assert
 (= (proj%%core!ops.arith.Rem./Output (REF $) (SINT 64) (REF $) (SINT 64)) $)
)
(assert
 (= (proj%core!ops.arith.Rem./Output (REF $) (SINT 64) (REF $) (SINT 64)) (SINT 64))
)
(assert
 (= (proj%%core!ops.arith.Rem./Output $ (SINT 64) $ (SINT 64)) $)
)
(assert
 (= (proj%core!ops.arith.Rem./Output $ (SINT 64) $ (SINT 64)) (SINT 64))
)
(assert
 (= (proj%%core!ops.arith.Rem./Output $ (SINT 64) (REF $) (SINT 64)) $)
)
(assert
 (= (proj%core!ops.arith.Rem./Output $ (SINT 64) (REF $) (SINT 64)) (SINT 64))
)
(declare-fun vstd!seq.Seq.len.? (Dcr Type Poly) Int)
(declare-fun vstd!seq.Seq.index.? (Dcr Type Poly Poly) Poly)
(declare-fun vstd!seq.impl&%0.spec_index.? (Dcr Type Poly Poly) Poly)
(declare-fun vstd!seq.Seq.subrange.? (Dcr Type Poly Poly Poly) Poly)
(declare-fun vstd!seq.Seq.empty.? (Dcr Type) Poly)
(declare-fun vstd!seq.Seq.new.? (Dcr Type Dcr Type Poly Poly) Poly)
(declare-fun vstd!seq.Seq.push.? (Dcr Type Poly Poly) Poly)
(declare-fun vstd!seq.Seq.add.? (Dcr Type Poly Poly) Poly)
(declare-fun vstd!seq.impl&%0.spec_add.? (Dcr Type Poly Poly) Poly)
(declare-fun vstd!std_specs.vec.spec_vec_len.? (Dcr Type Dcr Type Poly) Int)
(declare-fun vstd!view.View.view.? (Dcr Type Poly) Poly)
(declare-fun vstd!view.View.view%default%.? (Dcr Type Poly) Poly)
(declare-fun vstd!std_specs.ops.RemSpec.rem_req.? (Dcr Type Dcr Type Poly Poly) Poly)
(declare-fun vstd!std_specs.ops.RemSpec.rem_req%default%.? (Dcr Type Dcr Type Poly
  Poly
 ) Poly
)
(declare-fun vstd!std_specs.ops.RemSpec.obeys_rem_spec.? (Dcr Type Dcr Type) Poly)
(declare-fun vstd!std_specs.ops.RemSpec.obeys_rem_spec%default%.? (Dcr Type Dcr Type)
 Poly
)
(declare-fun vstd!std_specs.ops.RemSpec.rem_spec.? (Dcr Type Dcr Type Poly Poly) Poly)
(declare-fun vstd!std_specs.ops.RemSpec.rem_spec%default%.? (Dcr Type Dcr Type Poly
  Poly
 ) Poly
)
(declare-fun vstd!seq_lib.impl&%0.map.? (Dcr Type Dcr Type Poly Poly) Poly)
(declare-fun candidate!count_even.? (Poly) Int)
(declare-fun candidate!rec%count_even.? (Poly Fuel) Int)
(declare-fun candidate!count_odd.? (Poly) Int)
(declare-fun candidate!rec%count_odd.? (Poly Fuel) Int)
(declare-fun candidate!spec_min.? (Poly Poly) Int)
(declare-fun candidate!even_indices.? (Poly) vstd!seq.Seq<int.>.)
(declare-fun candidate!rec%even_indices.? (Poly Fuel) vstd!seq.Seq<int.>.)
(declare-fun candidate!odd_indices.? (Poly) vstd!seq.Seq<int.>.)
(declare-fun candidate!rec%odd_indices.? (Poly Fuel) vstd!seq.Seq<int.>.)
(declare-fun candidate!zip.? (Poly Poly) vstd!seq.Seq<tuple%2<int./int.>.>.)
(declare-fun candidate!rec%zip.? (Poly Poly Fuel) vstd!seq.Seq<tuple%2<int./int.>.>.)
(declare-fun candidate!is_valid_matching.? (Poly Poly Poly) Bool)
(declare-fun candidate!witness_matching.? (Poly Poly) vstd!seq.Seq<tuple%2<int./int.>.>.)
(declare-fun candidate!matching_upper_bound.? (Poly Poly) Int)
(assert
 (forall ((A&. Dcr) (A& Type) (self! Poly)) (!
   (=>
    (has_type self! (TYPE%vstd!seq.Seq. A&. A&))
    (<= 0 (vstd!seq.Seq.len.? A&. A& self!))
   )
   :pattern ((vstd!seq.Seq.len.? A&. A& self!))
   :qid internal_vstd!seq.Seq.len.?_pre_post_definition
   :skolemid skolem_internal_vstd!seq.Seq.len.?_pre_post_definition
)))
(declare-fun req%vstd!seq.Seq.index. (Dcr Type Poly Poly) Bool)
(declare-const %%global_location_label%%0 Bool)
(assert
 (forall ((A&. Dcr) (A& Type) (self! Poly) (i! Poly)) (!
   (= (req%vstd!seq.Seq.index. A&. A& self! i!) (=>
     %%global_location_label%%0
     (let
      ((tmp%%$ 0))
      (let
       ((tmp%%$1 (%I i!)))
       (let
        ((tmp%%$2 (vstd!seq.Seq.len.? A&. A& self!)))
        (and
         (<= tmp%%$ tmp%%$1)
         (< tmp%%$1 tmp%%$2)
   ))))))
   :pattern ((req%vstd!seq.Seq.index. A&. A& self! i!))
   :qid internal_req__vstd!seq.Seq.index._definition
   :skolemid skolem_internal_req__vstd!seq.Seq.index._definition
)))
(assert
 (forall ((A&. Dcr) (A& Type) (self! Poly) (i! Poly)) (!
   (=>
    (and
     (has_type self! (TYPE%vstd!seq.Seq. A&. A&))
     (has_type i! INT)
    )
    (has_type (vstd!seq.Seq.index.? A&. A& self! i!) A&)
   )
   :pattern ((vstd!seq.Seq.index.? A&. A& self! i!))
   :qid internal_vstd!seq.Seq.index.?_pre_post_definition
   :skolemid skolem_internal_vstd!seq.Seq.index.?_pre_post_definition
)))
(declare-fun req%vstd!seq.impl&%0.spec_index. (Dcr Type Poly Poly) Bool)
(declare-const %%global_location_label%%1 Bool)
(assert
 (forall ((A&. Dcr) (A& Type) (self! Poly) (i! Poly)) (!
   (= (req%vstd!seq.impl&%0.spec_index. A&. A& self! i!) (=>
     %%global_location_label%%1
     (let
      ((tmp%%$ 0))
      (let
       ((tmp%%$1 (%I i!)))
       (let
        ((tmp%%$2 (vstd!seq.Seq.len.? A&. A& self!)))
        (and
         (<= tmp%%$ tmp%%$1)
         (< tmp%%$1 tmp%%$2)
   ))))))
   :pattern ((req%vstd!seq.impl&%0.spec_index. A&. A& self! i!))
   :qid internal_req__vstd!seq.impl&__0.spec_index._definition
   :skolemid skolem_internal_req__vstd!seq.impl&__0.spec_index._definition
)))
(assert
 (fuel_bool_default fuel%vstd!seq.impl&%0.spec_index.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!seq.impl&%0.spec_index.)
  (forall ((A&. Dcr) (A& Type) (self! Poly) (i! Poly)) (!
    (= (vstd!seq.impl&%0.spec_index.? A&. A& self! i!) (vstd!seq.Seq.index.? A&. A& self!
      i!
    ))
    :pattern ((vstd!seq.impl&%0.spec_index.? A&. A& self! i!))
    :qid internal_vstd!seq.impl&__0.spec_index.?_definition
    :skolemid skolem_internal_vstd!seq.impl&__0.spec_index.?_definition
))))
(assert
 (forall ((A&. Dcr) (A& Type) (self! Poly) (i! Poly)) (!
   (=>
    (and
     (has_type self! (TYPE%vstd!seq.Seq. A&. A&))
     (has_type i! INT)
    )
    (has_type (vstd!seq.impl&%0.spec_index.? A&. A& self! i!) A&)
   )
   :pattern ((vstd!seq.impl&%0.spec_index.? A&. A& self! i!))
   :qid internal_vstd!seq.impl&__0.spec_index.?_pre_post_definition
   :skolemid skolem_internal_vstd!seq.impl&__0.spec_index.?_pre_post_definition
)))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_index_decreases.)
  (forall ((A&. Dcr) (A& Type) (s! Poly) (i! Poly)) (!
    (=>
     (and
      (has_type s! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type i! INT)
     )
     (=>
      (and
       (sized A&.)
       (let
        ((tmp%%$ 0))
        (let
         ((tmp%%$1 (%I i!)))
         (let
          ((tmp%%$2 (vstd!seq.Seq.len.? A&. A& s!)))
          (and
           (<= tmp%%$ tmp%%$1)
           (< tmp%%$1 tmp%%$2)
      )))))
      (height_lt (height (vstd!seq.Seq.index.? A&. A& s! i!)) (height s!))
    ))
    :pattern ((height (vstd!seq.Seq.index.? A&. A& s! i!)))
    :qid user_vstd__seq__axiom_seq_index_decreases_0
    :skolemid skolem_user_vstd__seq__axiom_seq_index_decreases_0
))))
(declare-fun req%vstd!seq.Seq.subrange. (Dcr Type Poly Poly Poly) Bool)
(declare-const %%global_location_label%%2 Bool)
(assert
 (forall ((A&. Dcr) (A& Type) (self! Poly) (start_inclusive! Poly) (end_exclusive! Poly))
  (!
   (= (req%vstd!seq.Seq.subrange. A&. A& self! start_inclusive! end_exclusive!) (=>
     %%global_location_label%%2
     (let
      ((tmp%%$ 0))
      (let
       ((tmp%%$1 (%I start_inclusive!)))
       (let
        ((tmp%%$2 (%I end_exclusive!)))
        (let
         ((tmp%%$3 (vstd!seq.Seq.len.? A&. A& self!)))
         (and
          (and
           (<= tmp%%$ tmp%%$1)
           (<= tmp%%$1 tmp%%$2)
          )
          (<= tmp%%$2 tmp%%$3)
   )))))))
   :pattern ((req%vstd!seq.Seq.subrange. A&. A& self! start_inclusive! end_exclusive!))
   :qid internal_req__vstd!seq.Seq.subrange._definition
   :skolemid skolem_internal_req__vstd!seq.Seq.subrange._definition
)))
(assert
 (forall ((A&. Dcr) (A& Type) (self! Poly) (start_inclusive! Poly) (end_exclusive! Poly))
  (!
   (=>
    (and
     (has_type self! (TYPE%vstd!seq.Seq. A&. A&))
     (has_type start_inclusive! INT)
     (has_type end_exclusive! INT)
    )
    (has_type (vstd!seq.Seq.subrange.? A&. A& self! start_inclusive! end_exclusive!) (
      TYPE%vstd!seq.Seq. A&. A&
   )))
   :pattern ((vstd!seq.Seq.subrange.? A&. A& self! start_inclusive! end_exclusive!))
   :qid internal_vstd!seq.Seq.subrange.?_pre_post_definition
   :skolemid skolem_internal_vstd!seq.Seq.subrange.?_pre_post_definition
)))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_subrange_decreases.)
  (forall ((A&. Dcr) (A& Type) (s! Poly) (i! Poly) (j! Poly)) (!
    (=>
     (and
      (has_type s! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type i! INT)
      (has_type j! INT)
     )
     (=>
      (and
       (and
        (sized A&.)
        (let
         ((tmp%%$ 0))
         (let
          ((tmp%%$1 (%I i!)))
          (let
           ((tmp%%$2 (%I j!)))
           (let
            ((tmp%%$3 (vstd!seq.Seq.len.? A&. A& s!)))
            (and
             (and
              (<= tmp%%$ tmp%%$1)
              (<= tmp%%$1 tmp%%$2)
             )
             (<= tmp%%$2 tmp%%$3)
       ))))))
       (< (vstd!seq.Seq.len.? A&. A& (vstd!seq.Seq.subrange.? A&. A& s! i! j!)) (vstd!seq.Seq.len.?
         A&. A& s!
      )))
      (height_lt (height (vstd!seq.Seq.subrange.? A&. A& s! i! j!)) (height s!))
    ))
    :pattern ((height (vstd!seq.Seq.subrange.? A&. A& s! i! j!)))
    :qid user_vstd__seq__axiom_seq_subrange_decreases_1
    :skolemid skolem_user_vstd__seq__axiom_seq_subrange_decreases_1
))))
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (has_type (vstd!seq.Seq.empty.? A&. A&) (TYPE%vstd!seq.Seq. A&. A&))
   :pattern ((vstd!seq.Seq.empty.? A&. A&))
   :qid internal_vstd!seq.Seq.empty.?_pre_post_definition
   :skolemid skolem_internal_vstd!seq.Seq.empty.?_pre_post_definition
)))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_empty.)
  (forall ((A&. Dcr) (A& Type)) (!
    (=>
     (sized A&.)
     (= (vstd!seq.Seq.len.? A&. A& (vstd!seq.Seq.empty.? A&. A&)) 0)
    )
    :pattern ((vstd!seq.Seq.len.? A&. A& (vstd!seq.Seq.empty.? A&. A&)))
    :qid user_vstd__seq__axiom_seq_empty_2
    :skolemid skolem_user_vstd__seq__axiom_seq_empty_2
))))
(assert
 (forall ((A&. Dcr) (A& Type) (impl%1&. Dcr) (impl%1& Type) (len! Poly) (f! Poly))
  (!
   (=>
    (and
     (has_type len! NAT)
     (has_type f! impl%1&)
    )
    (has_type (vstd!seq.Seq.new.? A&. A& impl%1&. impl%1& len! f!) (TYPE%vstd!seq.Seq.
      A&. A&
   )))
   :pattern ((vstd!seq.Seq.new.? A&. A& impl%1&. impl%1& len! f!))
   :qid internal_vstd!seq.Seq.new.?_pre_post_definition
   :skolemid skolem_internal_vstd!seq.Seq.new.?_pre_post_definition
)))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_new_len.)
  (forall ((A&. Dcr) (A& Type) (len! Poly) (f! Poly)) (!
    (=>
     (and
      (has_type len! NAT)
      (has_type f! (TYPE%fun%1. $ INT A&. A&))
     )
     (=>
      (sized A&.)
      (= (vstd!seq.Seq.len.? A&. A& (vstd!seq.Seq.new.? A&. A& $ (TYPE%fun%1. $ INT A&. A&)
         len! f!
        )
       ) (%I len!)
    )))
    :pattern ((vstd!seq.Seq.len.? A&. A& (vstd!seq.Seq.new.? A&. A& $ (TYPE%fun%1. $ INT
        A&. A&
       ) len! f!
    )))
    :qid user_vstd__seq__axiom_seq_new_len_3
    :skolemid skolem_user_vstd__seq__axiom_seq_new_len_3
))))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_new_index.)
  (forall ((A&. Dcr) (A& Type) (len! Poly) (f! Poly) (i! Poly)) (!
    (=>
     (and
      (has_type len! NAT)
      (has_type f! (TYPE%fun%1. $ INT A&. A&))
      (has_type i! INT)
     )
     (=>
      (and
       (sized A&.)
       (let
        ((tmp%%$ 0))
        (let
         ((tmp%%$1 (%I i!)))
         (let
          ((tmp%%$2 (%I len!)))
          (and
           (<= tmp%%$ tmp%%$1)
           (< tmp%%$1 tmp%%$2)
      )))))
      (= (vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.new.? A&. A& $ (TYPE%fun%1. $ INT A&. A&)
         len! f!
        ) i!
       ) (%%apply%%0 (%Poly%fun%1. f!) i!)
    )))
    :pattern ((vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.new.? A&. A& $ (TYPE%fun%1. $ INT
        A&. A&
       ) len! f!
      ) i!
    ))
    :qid user_vstd__seq__axiom_seq_new_index_4
    :skolemid skolem_user_vstd__seq__axiom_seq_new_index_4
))))
(assert
 (forall ((A&. Dcr) (A& Type) (self! Poly) (a! Poly)) (!
   (=>
    (and
     (has_type self! (TYPE%vstd!seq.Seq. A&. A&))
     (has_type a! A&)
    )
    (has_type (vstd!seq.Seq.push.? A&. A& self! a!) (TYPE%vstd!seq.Seq. A&. A&))
   )
   :pattern ((vstd!seq.Seq.push.? A&. A& self! a!))
   :qid internal_vstd!seq.Seq.push.?_pre_post_definition
   :skolemid skolem_internal_vstd!seq.Seq.push.?_pre_post_definition
)))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_push_len.)
  (forall ((A&. Dcr) (A& Type) (s! Poly) (a! Poly)) (!
    (=>
     (and
      (has_type s! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type a! A&)
     )
     (=>
      (sized A&.)
      (= (vstd!seq.Seq.len.? A&. A& (vstd!seq.Seq.push.? A&. A& s! a!)) (nClip (Add (vstd!seq.Seq.len.?
          A&. A& s!
         ) 1
    )))))
    :pattern ((vstd!seq.Seq.len.? A&. A& (vstd!seq.Seq.push.? A&. A& s! a!)))
    :qid user_vstd__seq__axiom_seq_push_len_5
    :skolemid skolem_user_vstd__seq__axiom_seq_push_len_5
))))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_push_index_same.)
  (forall ((A&. Dcr) (A& Type) (s! Poly) (a! Poly) (i! Poly)) (!
    (=>
     (and
      (has_type s! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type a! A&)
      (has_type i! INT)
     )
     (=>
      (and
       (sized A&.)
       (= (%I i!) (vstd!seq.Seq.len.? A&. A& s!))
      )
      (= (vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.push.? A&. A& s! a!) i!) a!)
    ))
    :pattern ((vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.push.? A&. A& s! a!) i!))
    :qid user_vstd__seq__axiom_seq_push_index_same_6
    :skolemid skolem_user_vstd__seq__axiom_seq_push_index_same_6
))))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_push_index_different.)
  (forall ((A&. Dcr) (A& Type) (s! Poly) (a! Poly) (i! Poly)) (!
    (=>
     (and
      (has_type s! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type a! A&)
      (has_type i! INT)
     )
     (=>
      (and
       (sized A&.)
       (let
        ((tmp%%$ 0))
        (let
         ((tmp%%$1 (%I i!)))
         (let
          ((tmp%%$2 (vstd!seq.Seq.len.? A&. A& s!)))
          (and
           (<= tmp%%$ tmp%%$1)
           (< tmp%%$1 tmp%%$2)
      )))))
      (= (vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.push.? A&. A& s! a!) i!) (vstd!seq.Seq.index.?
        A&. A& s! i!
    ))))
    :pattern ((vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.push.? A&. A& s! a!) i!))
    :qid user_vstd__seq__axiom_seq_push_index_different_7
    :skolemid skolem_user_vstd__seq__axiom_seq_push_index_different_7
))))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_ext_equal.)
  (forall ((A&. Dcr) (A& Type) (s1! Poly) (s2! Poly)) (!
    (=>
     (and
      (has_type s1! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type s2! (TYPE%vstd!seq.Seq. A&. A&))
     )
     (=>
      (sized A&.)
      (= (ext_eq false (TYPE%vstd!seq.Seq. A&. A&) s1! s2!) (and
        (= (vstd!seq.Seq.len.? A&. A& s1!) (vstd!seq.Seq.len.? A&. A& s2!))
        (forall ((i$ Poly)) (!
          (=>
           (has_type i$ INT)
           (=>
            (let
             ((tmp%%$ 0))
             (let
              ((tmp%%$1 (%I i$)))
              (let
               ((tmp%%$2 (vstd!seq.Seq.len.? A&. A& s1!)))
               (and
                (<= tmp%%$ tmp%%$1)
                (< tmp%%$1 tmp%%$2)
            ))))
            (= (vstd!seq.Seq.index.? A&. A& s1! i$) (vstd!seq.Seq.index.? A&. A& s2! i$))
          ))
          :pattern ((vstd!seq.Seq.index.? A&. A& s1! i$))
          :pattern ((vstd!seq.Seq.index.? A&. A& s2! i$))
          :qid user_vstd__seq__axiom_seq_ext_equal_8
          :skolemid skolem_user_vstd__seq__axiom_seq_ext_equal_8
    ))))))
    :pattern ((ext_eq false (TYPE%vstd!seq.Seq. A&. A&) s1! s2!))
    :qid user_vstd__seq__axiom_seq_ext_equal_9
    :skolemid skolem_user_vstd__seq__axiom_seq_ext_equal_9
))))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_ext_equal_deep.)
  (forall ((A&. Dcr) (A& Type) (s1! Poly) (s2! Poly)) (!
    (=>
     (and
      (has_type s1! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type s2! (TYPE%vstd!seq.Seq. A&. A&))
     )
     (=>
      (sized A&.)
      (= (ext_eq true (TYPE%vstd!seq.Seq. A&. A&) s1! s2!) (and
        (= (vstd!seq.Seq.len.? A&. A& s1!) (vstd!seq.Seq.len.? A&. A& s2!))
        (forall ((i$ Poly)) (!
          (=>
           (has_type i$ INT)
           (=>
            (let
             ((tmp%%$ 0))
             (let
              ((tmp%%$1 (%I i$)))
              (let
               ((tmp%%$2 (vstd!seq.Seq.len.? A&. A& s1!)))
               (and
                (<= tmp%%$ tmp%%$1)
                (< tmp%%$1 tmp%%$2)
            ))))
            (ext_eq true A& (vstd!seq.Seq.index.? A&. A& s1! i$) (vstd!seq.Seq.index.? A&. A& s2!
              i$
          ))))
          :pattern ((vstd!seq.Seq.index.? A&. A& s1! i$))
          :pattern ((vstd!seq.Seq.index.? A&. A& s2! i$))
          :qid user_vstd__seq__axiom_seq_ext_equal_deep_10
          :skolemid skolem_user_vstd__seq__axiom_seq_ext_equal_deep_10
    ))))))
    :pattern ((ext_eq true (TYPE%vstd!seq.Seq. A&. A&) s1! s2!))
    :qid user_vstd__seq__axiom_seq_ext_equal_deep_11
    :skolemid skolem_user_vstd__seq__axiom_seq_ext_equal_deep_11
))))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_subrange_len.)
  (forall ((A&. Dcr) (A& Type) (s! Poly) (j! Poly) (k! Poly)) (!
    (=>
     (and
      (has_type s! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type j! INT)
      (has_type k! INT)
     )
     (=>
      (and
       (sized A&.)
       (let
        ((tmp%%$ 0))
        (let
         ((tmp%%$1 (%I j!)))
         (let
          ((tmp%%$2 (%I k!)))
          (let
           ((tmp%%$3 (vstd!seq.Seq.len.? A&. A& s!)))
           (and
            (and
             (<= tmp%%$ tmp%%$1)
             (<= tmp%%$1 tmp%%$2)
            )
            (<= tmp%%$2 tmp%%$3)
      ))))))
      (= (vstd!seq.Seq.len.? A&. A& (vstd!seq.Seq.subrange.? A&. A& s! j! k!)) (Sub (%I k!)
        (%I j!)
    ))))
    :pattern ((vstd!seq.Seq.len.? A&. A& (vstd!seq.Seq.subrange.? A&. A& s! j! k!)))
    :qid user_vstd__seq__axiom_seq_subrange_len_12
    :skolemid skolem_user_vstd__seq__axiom_seq_subrange_len_12
))))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_subrange_index.)
  (forall ((A&. Dcr) (A& Type) (s! Poly) (j! Poly) (k! Poly) (i! Poly)) (!
    (=>
     (and
      (has_type s! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type j! INT)
      (has_type k! INT)
      (has_type i! INT)
     )
     (=>
      (and
       (and
        (sized A&.)
        (let
         ((tmp%%$ 0))
         (let
          ((tmp%%$1 (%I j!)))
          (let
           ((tmp%%$2 (%I k!)))
           (let
            ((tmp%%$3 (vstd!seq.Seq.len.? A&. A& s!)))
            (and
             (and
              (<= tmp%%$ tmp%%$1)
              (<= tmp%%$1 tmp%%$2)
             )
             (<= tmp%%$2 tmp%%$3)
       ))))))
       (let
        ((tmp%%$ 0))
        (let
         ((tmp%%$5 (%I i!)))
         (let
          ((tmp%%$6 (Sub (%I k!) (%I j!))))
          (and
           (<= tmp%%$ tmp%%$5)
           (< tmp%%$5 tmp%%$6)
      )))))
      (= (vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.subrange.? A&. A& s! j! k!) i!) (vstd!seq.Seq.index.?
        A&. A& s! (I (Add (%I i!) (%I j!)))
    ))))
    :pattern ((vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.subrange.? A&. A& s! j! k!) i!))
    :qid user_vstd__seq__axiom_seq_subrange_index_13
    :skolemid skolem_user_vstd__seq__axiom_seq_subrange_index_13
))))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.lemma_seq_two_subranges_index.)
  (forall ((A&. Dcr) (A& Type) (s! Poly) (j! Poly) (k1! Poly) (k2! Poly) (i! Poly))
   (!
    (=>
     (and
      (has_type s! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type j! INT)
      (has_type k1! INT)
      (has_type k2! INT)
      (has_type i! INT)
     )
     (=>
      (and
       (and
        (and
         (and
          (sized A&.)
          (let
           ((tmp%%$ 0))
           (let
            ((tmp%%$1 (%I j!)))
            (let
             ((tmp%%$2 (%I k1!)))
             (let
              ((tmp%%$3 (vstd!seq.Seq.len.? A&. A& s!)))
              (and
               (and
                (<= tmp%%$ tmp%%$1)
                (<= tmp%%$1 tmp%%$2)
               )
               (<= tmp%%$2 tmp%%$3)
         ))))))
         (let
          ((tmp%%$ 0))
          (let
           ((tmp%%$5 (%I j!)))
           (let
            ((tmp%%$6 (%I k2!)))
            (let
             ((tmp%%$7 (vstd!seq.Seq.len.? A&. A& s!)))
             (and
              (and
               (<= tmp%%$ tmp%%$5)
               (<= tmp%%$5 tmp%%$6)
              )
              (<= tmp%%$6 tmp%%$7)
        ))))))
        (let
         ((tmp%%$ 0))
         (let
          ((tmp%%$9 (%I i!)))
          (let
           ((tmp%%$10 (Sub (%I k1!) (%I j!))))
           (and
            (<= tmp%%$ tmp%%$9)
            (< tmp%%$9 tmp%%$10)
       )))))
       (let
        ((tmp%%$ 0))
        (let
         ((tmp%%$12 (%I i!)))
         (let
          ((tmp%%$13 (Sub (%I k2!) (%I j!))))
          (and
           (<= tmp%%$ tmp%%$12)
           (< tmp%%$12 tmp%%$13)
      )))))
      (= (vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.subrange.? A&. A& s! j! k1!) i!) (vstd!seq.Seq.index.?
        A&. A& (vstd!seq.Seq.subrange.? A&. A& s! j! k2!) i!
    ))))
    :pattern ((vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.subrange.? A&. A& s! j! k1!) i!)
     (vstd!seq.Seq.subrange.? A&. A& s! j! k2!)
    )
    :qid user_vstd__seq__lemma_seq_two_subranges_index_14
    :skolemid skolem_user_vstd__seq__lemma_seq_two_subranges_index_14
))))
(assert
 (forall ((A&. Dcr) (A& Type) (self! Poly) (rhs! Poly)) (!
   (=>
    (and
     (has_type self! (TYPE%vstd!seq.Seq. A&. A&))
     (has_type rhs! (TYPE%vstd!seq.Seq. A&. A&))
    )
    (has_type (vstd!seq.Seq.add.? A&. A& self! rhs!) (TYPE%vstd!seq.Seq. A&. A&))
   )
   :pattern ((vstd!seq.Seq.add.? A&. A& self! rhs!))
   :qid internal_vstd!seq.Seq.add.?_pre_post_definition
   :skolemid skolem_internal_vstd!seq.Seq.add.?_pre_post_definition
)))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_add_len.)
  (forall ((A&. Dcr) (A& Type) (s1! Poly) (s2! Poly)) (!
    (=>
     (and
      (has_type s1! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type s2! (TYPE%vstd!seq.Seq. A&. A&))
     )
     (=>
      (sized A&.)
      (= (vstd!seq.Seq.len.? A&. A& (vstd!seq.Seq.add.? A&. A& s1! s2!)) (nClip (Add (vstd!seq.Seq.len.?
          A&. A& s1!
         ) (vstd!seq.Seq.len.? A&. A& s2!)
    )))))
    :pattern ((vstd!seq.Seq.len.? A&. A& (vstd!seq.Seq.add.? A&. A& s1! s2!)))
    :qid user_vstd__seq__axiom_seq_add_len_15
    :skolemid skolem_user_vstd__seq__axiom_seq_add_len_15
))))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_add_index1.)
  (forall ((A&. Dcr) (A& Type) (s1! Poly) (s2! Poly) (i! Poly)) (!
    (=>
     (and
      (has_type s1! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type s2! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type i! INT)
     )
     (=>
      (and
       (sized A&.)
       (let
        ((tmp%%$ 0))
        (let
         ((tmp%%$1 (%I i!)))
         (let
          ((tmp%%$2 (vstd!seq.Seq.len.? A&. A& s1!)))
          (and
           (<= tmp%%$ tmp%%$1)
           (< tmp%%$1 tmp%%$2)
      )))))
      (= (vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.add.? A&. A& s1! s2!) i!) (vstd!seq.Seq.index.?
        A&. A& s1! i!
    ))))
    :pattern ((vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.add.? A&. A& s1! s2!) i!))
    :qid user_vstd__seq__axiom_seq_add_index1_16
    :skolemid skolem_user_vstd__seq__axiom_seq_add_index1_16
))))
(assert
 (=>
  (fuel_bool fuel%vstd!seq.axiom_seq_add_index2.)
  (forall ((A&. Dcr) (A& Type) (s1! Poly) (s2! Poly) (i! Poly)) (!
    (=>
     (and
      (has_type s1! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type s2! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type i! INT)
     )
     (=>
      (and
       (sized A&.)
       (let
        ((tmp%%$ (vstd!seq.Seq.len.? A&. A& s1!)))
        (let
         ((tmp%%$1 (%I i!)))
         (let
          ((tmp%%$2 (nClip (Add (vstd!seq.Seq.len.? A&. A& s1!) (vstd!seq.Seq.len.? A&. A& s2!)))))
          (and
           (<= tmp%%$ tmp%%$1)
           (< tmp%%$1 tmp%%$2)
      )))))
      (= (vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.add.? A&. A& s1! s2!) i!) (vstd!seq.Seq.index.?
        A&. A& s2! (I (Sub (%I i!) (vstd!seq.Seq.len.? A&. A& s1!)))
    ))))
    :pattern ((vstd!seq.Seq.index.? A&. A& (vstd!seq.Seq.add.? A&. A& s1! s2!) i!))
    :qid user_vstd__seq__axiom_seq_add_index2_17
    :skolemid skolem_user_vstd__seq__axiom_seq_add_index2_17
))))
(assert
 (fuel_bool_default fuel%vstd!seq.impl&%0.spec_add.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!seq.impl&%0.spec_add.)
  (forall ((A&. Dcr) (A& Type) (self! Poly) (rhs! Poly)) (!
    (= (vstd!seq.impl&%0.spec_add.? A&. A& self! rhs!) (vstd!seq.Seq.add.? A&. A& self!
      rhs!
    ))
    :pattern ((vstd!seq.impl&%0.spec_add.? A&. A& self! rhs!))
    :qid internal_vstd!seq.impl&__0.spec_add.?_definition
    :skolemid skolem_internal_vstd!seq.impl&__0.spec_add.?_definition
))))
(assert
 (forall ((A&. Dcr) (A& Type) (self! Poly) (rhs! Poly)) (!
   (=>
    (and
     (has_type self! (TYPE%vstd!seq.Seq. A&. A&))
     (has_type rhs! (TYPE%vstd!seq.Seq. A&. A&))
    )
    (has_type (vstd!seq.impl&%0.spec_add.? A&. A& self! rhs!) (TYPE%vstd!seq.Seq. A&. A&))
   )
   :pattern ((vstd!seq.impl&%0.spec_add.? A&. A& self! rhs!))
   :qid internal_vstd!seq.impl&__0.spec_add.?_pre_post_definition
   :skolemid skolem_internal_vstd!seq.impl&__0.spec_add.?_pre_post_definition
)))
(assert
 (=>
  (fuel_bool fuel%vstd!seq_lib.impl&%0.add_empty_left.)
  (forall ((A&. Dcr) (A& Type) (a! Poly) (b! Poly)) (!
    (=>
     (and
      (has_type a! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type b! (TYPE%vstd!seq.Seq. A&. A&))
     )
     (=>
      (and
       (sized A&.)
       (= (vstd!seq.Seq.len.? A&. A& a!) 0)
      )
      (= (vstd!seq.Seq.add.? A&. A& a! b!) b!)
    ))
    :pattern ((vstd!seq.Seq.add.? A&. A& a! b!))
    :qid user_vstd__seq_lib__impl&%0__add_empty_left_18
    :skolemid skolem_user_vstd__seq_lib__impl&%0__add_empty_left_18
))))
(assert
 (=>
  (fuel_bool fuel%vstd!seq_lib.impl&%0.add_empty_right.)
  (forall ((A&. Dcr) (A& Type) (a! Poly) (b! Poly)) (!
    (=>
     (and
      (has_type a! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type b! (TYPE%vstd!seq.Seq. A&. A&))
     )
     (=>
      (and
       (sized A&.)
       (= (vstd!seq.Seq.len.? A&. A& b!) 0)
      )
      (= (vstd!seq.Seq.add.? A&. A& a! b!) a!)
    ))
    :pattern ((vstd!seq.Seq.add.? A&. A& a! b!))
    :qid user_vstd__seq_lib__impl&%0__add_empty_right_19
    :skolemid skolem_user_vstd__seq_lib__impl&%0__add_empty_right_19
))))
(assert
 (=>
  (fuel_bool fuel%vstd!seq_lib.impl&%0.push_distributes_over_add.)
  (forall ((A&. Dcr) (A& Type) (a! Poly) (b! Poly) (elt! Poly)) (!
    (=>
     (and
      (has_type a! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type b! (TYPE%vstd!seq.Seq. A&. A&))
      (has_type elt! A&)
     )
     (=>
      (sized A&.)
      (= (vstd!seq.Seq.push.? A&. A& (vstd!seq.Seq.add.? A&. A& a! b!) elt!) (vstd!seq.Seq.add.?
        A&. A& a! (vstd!seq.Seq.push.? A&. A& b! elt!)
    ))))
    :pattern ((vstd!seq.Seq.push.? A&. A& (vstd!seq.Seq.add.? A&. A& a! b!) elt!))
    :qid user_vstd__seq_lib__impl&%0__push_distributes_over_add_20
    :skolemid skolem_user_vstd__seq_lib__impl&%0__push_distributes_over_add_20
))))
(assert
 (forall ((T&. Dcr) (T& Type) (A&. Dcr) (A& Type) (v! Poly)) (!
   (=>
    (has_type v! (TYPE%alloc!vec.Vec. T&. T& A&. A&))
    (uInv SZ (vstd!std_specs.vec.spec_vec_len.? T&. T& A&. A& v!))
   )
   :pattern ((vstd!std_specs.vec.spec_vec_len.? T&. T& A&. A& v!))
   :qid internal_vstd!std_specs.vec.spec_vec_len.?_pre_post_definition
   :skolemid skolem_internal_vstd!std_specs.vec.spec_vec_len.?_pre_post_definition
)))
(assert
 (forall ((Self%&. Dcr) (Self%& Type) (self! Poly)) (!
   (=>
    (has_type self! Self%&)
    (has_type (vstd!view.View.view.? Self%&. Self%& self!) (proj%vstd!view.View./V Self%&.
      Self%&
   )))
   :pattern ((vstd!view.View.view.? Self%&. Self%& self!))
   :qid internal_vstd!view.View.view.?_pre_post_definition
   :skolemid skolem_internal_vstd!view.View.view.?_pre_post_definition
)))
(assert
 (forall ((T&. Dcr) (T& Type) (A&. Dcr) (A& Type)) (!
   (=>
    (and
     (sized T&.)
     (sized A&.)
     (tr_bound%core!alloc.Allocator. A&. A&)
    )
    (tr_bound%vstd!view.View. $ (TYPE%alloc!vec.Vec. T&. T& A&. A&))
   )
   :pattern ((tr_bound%vstd!view.View. $ (TYPE%alloc!vec.Vec. T&. T& A&. A&)))
   :qid internal_vstd__view__impl&__8_trait_impl_definition
   :skolemid skolem_internal_vstd__view__impl&__8_trait_impl_definition
)))
(assert
 (=>
  (fuel_bool fuel%vstd!std_specs.vec.axiom_spec_len.)
  (forall ((T&. Dcr) (T& Type) (A&. Dcr) (A& Type) (v! Poly)) (!
    (=>
     (has_type v! (TYPE%alloc!vec.Vec. T&. T& A&. A&))
     (=>
      (and
       (and
        (sized T&.)
        (sized A&.)
       )
       (tr_bound%core!alloc.Allocator. A&. A&)
      )
      (= (vstd!std_specs.vec.spec_vec_len.? T&. T& A&. A& v!) (vstd!seq.Seq.len.? T&. T&
        (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. T&. T& A&. A&) v!)
    ))))
    :pattern ((vstd!std_specs.vec.spec_vec_len.? T&. T& A&. A& v!))
    :qid user_vstd__std_specs__vec__axiom_spec_len_21
    :skolemid skolem_user_vstd__std_specs__vec__axiom_spec_len_21
))))
(assert
 (tr_bound%core!alloc.Allocator. $ TYPE%alloc!alloc.Global.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!std_specs.vec.axiom_vec_has_resolved.)
  (forall ((T&. Dcr) (T& Type) (vec! Poly) (i! Poly)) (!
    (=>
     (and
      (has_type vec! (TYPE%alloc!vec.Vec. T&. T& $ TYPE%alloc!alloc.Global.))
      (has_type i! INT)
     )
     (=>
      (sized T&.)
      (=>
       (let
        ((tmp%%$ 0))
        (let
         ((tmp%%$1 (%I i!)))
         (let
          ((tmp%%$2 (vstd!std_specs.vec.spec_vec_len.? T&. T& $ TYPE%alloc!alloc.Global. vec!)))
          (and
           (<= tmp%%$ tmp%%$1)
           (< tmp%%$1 tmp%%$2)
       ))))
       (=>
        (has_resolved $ (TYPE%alloc!vec.Vec. T&. T& $ TYPE%alloc!alloc.Global.) vec!)
        (has_resolved T&. T& (vstd!seq.Seq.index.? T&. T& (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec.
            T&. T& $ TYPE%alloc!alloc.Global.
           ) vec!
          ) i!
    ))))))
    :pattern ((has_resolved $ (TYPE%alloc!vec.Vec. T&. T& $ TYPE%alloc!alloc.Global.) vec!)
     (vstd!seq.Seq.index.? T&. T& (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. T&. T& $
        TYPE%alloc!alloc.Global.
       ) vec!
      ) i!
    ))
    :qid user_vstd__std_specs__vec__axiom_vec_has_resolved_22
    :skolemid skolem_user_vstd__std_specs__vec__axiom_vec_has_resolved_22
))))
(assert
 (forall ((Self%&. Dcr) (Self%& Type) (Rhs&. Dcr) (Rhs& Type) (self! Poly) (rhs! Poly))
  (!
   (=>
    (and
     (has_type self! Self%&)
     (has_type rhs! Rhs&)
    )
    (has_type (vstd!std_specs.ops.RemSpec.rem_req.? Self%&. Self%& Rhs&. Rhs& self! rhs!)
     BOOL
   ))
   :pattern ((vstd!std_specs.ops.RemSpec.rem_req.? Self%&. Self%& Rhs&. Rhs& self! rhs!))
   :qid internal_vstd!std_specs.ops.RemSpec.rem_req.?_pre_post_definition
   :skolemid skolem_internal_vstd!std_specs.ops.RemSpec.rem_req.?_pre_post_definition
)))
(assert
 (forall ((Self%&. Dcr) (Self%& Type) (Rhs&. Dcr) (Rhs& Type)) (!
   (has_type (vstd!std_specs.ops.RemSpec.obeys_rem_spec.? Self%&. Self%& Rhs&. Rhs&)
    BOOL
   )
   :pattern ((vstd!std_specs.ops.RemSpec.obeys_rem_spec.? Self%&. Self%& Rhs&. Rhs&))
   :qid internal_vstd!std_specs.ops.RemSpec.obeys_rem_spec.?_pre_post_definition
   :skolemid skolem_internal_vstd!std_specs.ops.RemSpec.obeys_rem_spec.?_pre_post_definition
)))
(assert
 (forall ((Self%&. Dcr) (Self%& Type) (Rhs&. Dcr) (Rhs& Type) (self! Poly) (rhs! Poly))
  (!
   (=>
    (and
     (has_type self! Self%&)
     (has_type rhs! Rhs&)
    )
    (has_type (vstd!std_specs.ops.RemSpec.rem_spec.? Self%&. Self%& Rhs&. Rhs& self! rhs!)
     (proj%core!ops.arith.Rem./Output Self%&. Self%& Rhs&. Rhs&)
   ))
   :pattern ((vstd!std_specs.ops.RemSpec.rem_spec.? Self%&. Self%& Rhs&. Rhs& self! rhs!))
   :qid internal_vstd!std_specs.ops.RemSpec.rem_spec.?_pre_post_definition
   :skolemid skolem_internal_vstd!std_specs.ops.RemSpec.rem_spec.?_pre_post_definition
)))
(declare-fun req%core!ops.arith.Rem.rem. (Dcr Type Dcr Type Poly Poly) Bool)
(declare-const %%global_location_label%%3 Bool)
(assert
 (forall ((Self%&. Dcr) (Self%& Type) (Rhs&. Dcr) (Rhs& Type) (self! Poly) (rhs! Poly))
  (!
   (= (req%core!ops.arith.Rem.rem. Self%&. Self%& Rhs&. Rhs& self! rhs!) (=>
     %%global_location_label%%3
     (%B (vstd!std_specs.ops.RemSpec.rem_req.? Self%&. Self%& Rhs&. Rhs& self! rhs!))
   ))
   :pattern ((req%core!ops.arith.Rem.rem. Self%&. Self%& Rhs&. Rhs& self! rhs!))
   :qid internal_req__core!ops.arith.Rem.rem._definition
   :skolemid skolem_internal_req__core!ops.arith.Rem.rem._definition
)))
(declare-fun ens%core!ops.arith.Rem.rem. (Dcr Type Dcr Type Poly Poly Poly) Bool)
(assert
 (forall ((Self%&. Dcr) (Self%& Type) (Rhs&. Dcr) (Rhs& Type) (self! Poly) (rhs! Poly)
   (ret! Poly)
  ) (!
   (= (ens%core!ops.arith.Rem.rem. Self%&. Self%& Rhs&. Rhs& self! rhs! ret!) (and
     (has_type ret! (proj%core!ops.arith.Rem./Output Self%&. Self%& Rhs&. Rhs&))
     (=>
      (%B (vstd!std_specs.ops.RemSpec.obeys_rem_spec.? Self%&. Self%& Rhs&. Rhs&))
      (= ret! (vstd!std_specs.ops.RemSpec.rem_spec.? Self%&. Self%& Rhs&. Rhs& self! rhs!))
   )))
   :pattern ((ens%core!ops.arith.Rem.rem. Self%&. Self%& Rhs&. Rhs& self! rhs! ret!))
   :qid internal_ens__core!ops.arith.Rem.rem._definition
   :skolemid skolem_internal_ens__core!ops.arith.Rem.rem._definition
)))
(declare-fun req%vstd!std_specs.vec.vec_index. (Dcr Type Dcr Type Poly Int) Bool)
(declare-const %%global_location_label%%4 Bool)
(assert
 (forall ((T&. Dcr) (T& Type) (A&. Dcr) (A& Type) (vec! Poly) (i! Int)) (!
   (= (req%vstd!std_specs.vec.vec_index. T&. T& A&. A& vec! i!) (=>
     %%global_location_label%%4
     (< i! (vstd!seq.Seq.len.? T&. T& (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. T&. T&
         A&. A&
        ) vec!
   )))))
   :pattern ((req%vstd!std_specs.vec.vec_index. T&. T& A&. A& vec! i!))
   :qid internal_req__vstd!std_specs.vec.vec_index._definition
   :skolemid skolem_internal_req__vstd!std_specs.vec.vec_index._definition
)))
(declare-fun ens%vstd!std_specs.vec.vec_index. (Dcr Type Dcr Type Poly Int Poly) Bool)
(assert
 (forall ((T&. Dcr) (T& Type) (A&. Dcr) (A& Type) (vec! Poly) (i! Int) (element! Poly))
  (!
   (= (ens%vstd!std_specs.vec.vec_index. T&. T& A&. A& vec! i! element!) (and
     (has_type element! T&)
     (= element! (vstd!seq.Seq.index.? T&. T& (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec.
         T&. T& A&. A&
        ) vec!
       ) (I i!)
   ))))
   :pattern ((ens%vstd!std_specs.vec.vec_index. T&. T& A&. A& vec! i! element!))
   :qid internal_ens__vstd!std_specs.vec.vec_index._definition
   :skolemid skolem_internal_ens__vstd!std_specs.vec.vec_index._definition
)))
(declare-fun ens%alloc!vec.impl&%1.len. (Dcr Type Dcr Type Poly Int) Bool)
(assert
 (forall ((T&. Dcr) (T& Type) (A&. Dcr) (A& Type) (vec! Poly) (len! Int)) (!
   (= (ens%alloc!vec.impl&%1.len. T&. T& A&. A& vec! len!) (and
     (uInv SZ len!)
     (= len! (vstd!std_specs.vec.spec_vec_len.? T&. T& A&. A& vec!))
   ))
   :pattern ((ens%alloc!vec.impl&%1.len. T&. T& A&. A& vec! len!))
   :qid internal_ens__alloc!vec.impl&__1.len._definition
   :skolemid skolem_internal_ens__alloc!vec.impl&__1.len._definition
)))
(assert
 (fuel_bool_default fuel%vstd!std_specs.ops.impl&%67.obeys_rem_spec.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!std_specs.ops.impl&%67.obeys_rem_spec.)
  (= (vstd!std_specs.ops.RemSpec.obeys_rem_spec.? $ USIZE $ USIZE) (B true))
))
(assert
 (fuel_bool_default fuel%vstd!std_specs.ops.impl&%67.rem_req.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!std_specs.ops.impl&%67.rem_req.)
  (forall ((self! Poly) (rhs! Poly)) (!
    (= (vstd!std_specs.ops.RemSpec.rem_req.? $ USIZE $ USIZE self! rhs!) (B (not (= (%I rhs!)
        0
    ))))
    :pattern ((vstd!std_specs.ops.RemSpec.rem_req.? $ USIZE $ USIZE self! rhs!))
    :qid internal_vstd!std_specs.ops.RemSpec.rem_req.?_definition
    :skolemid skolem_internal_vstd!std_specs.ops.RemSpec.rem_req.?_definition
))))
(assert
 (fuel_bool_default fuel%vstd!std_specs.ops.impl&%67.rem_spec.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!std_specs.ops.impl&%67.rem_spec.)
  (forall ((self! Poly) (rhs! Poly)) (!
    (= (vstd!std_specs.ops.RemSpec.rem_spec.? $ USIZE $ USIZE self! rhs!) (I (EucMod (%I
        self!
       ) (%I rhs!)
    )))
    :pattern ((vstd!std_specs.ops.RemSpec.rem_spec.? $ USIZE $ USIZE self! rhs!))
    :qid internal_vstd!std_specs.ops.RemSpec.rem_spec.?_definition
    :skolemid skolem_internal_vstd!std_specs.ops.RemSpec.rem_spec.?_definition
))))
(assert
 (fuel_bool_default fuel%vstd!std_specs.ops.impl&%65.obeys_rem_spec.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!std_specs.ops.impl&%65.obeys_rem_spec.)
  (= (vstd!std_specs.ops.RemSpec.obeys_rem_spec.? $ (SINT 64) $ (SINT 64)) (B true))
))
(assert
 (fuel_bool_default fuel%vstd!std_specs.ops.impl&%65.rem_req.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!std_specs.ops.impl&%65.rem_req.)
  (forall ((self! Poly) (rhs! Poly)) (!
    (= (vstd!std_specs.ops.RemSpec.rem_req.? $ (SINT 64) $ (SINT 64) self! rhs!) (B (and
       (not (= (%I rhs!) 0))
       (not (and
         (= (%I self!) (- 9223372036854775808))
         (= (%I rhs!) (Sub 0 1))
    )))))
    :pattern ((vstd!std_specs.ops.RemSpec.rem_req.? $ (SINT 64) $ (SINT 64) self! rhs!))
    :qid internal_vstd!std_specs.ops.RemSpec.rem_req.?_definition
    :skolemid skolem_internal_vstd!std_specs.ops.RemSpec.rem_req.?_definition
))))
(assert
 (fuel_bool_default fuel%vstd!std_specs.ops.impl&%65.rem_spec.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!std_specs.ops.impl&%65.rem_spec.)
  (forall ((self! Poly) (rhs! Poly)) (!
    (= (vstd!std_specs.ops.RemSpec.rem_spec.? $ (SINT 64) $ (SINT 64) self! rhs!) (I (ite
       (>= (%I self!) 0)
       (iClip 64 (EucMod (%I self!) (%I rhs!)))
       (iClip 64 (Sub 0 (EucMod (Sub 0 (%I self!)) (%I rhs!))))
    )))
    :pattern ((vstd!std_specs.ops.RemSpec.rem_spec.? $ (SINT 64) $ (SINT 64) self! rhs!))
    :qid internal_vstd!std_specs.ops.RemSpec.rem_spec.?_definition
    :skolemid skolem_internal_vstd!std_specs.ops.RemSpec.rem_spec.?_definition
))))
(assert
 (fuel_bool_default fuel%vstd!seq_lib.impl&%0.map.)
)
(declare-fun %%lambda%%0 (Dcr Type Poly %%Function%%) %%Function%%)
(assert
 (forall ((%%hole%%0 Dcr) (%%hole%%1 Type) (%%hole%%2 Poly) (%%hole%%3 %%Function%%)
   (i$ Poly)
  ) (!
   (= (%%apply%%0 (%%lambda%%0 %%hole%%0 %%hole%%1 %%hole%%2 %%hole%%3) i$) (%%apply%%1
     %%hole%%3 i$ (vstd!seq.Seq.index.? %%hole%%0 %%hole%%1 %%hole%%2 i$)
   ))
   :pattern ((%%apply%%0 (%%lambda%%0 %%hole%%0 %%hole%%1 %%hole%%2 %%hole%%3) i$))
)))
(assert
 (=>
  (fuel_bool fuel%vstd!seq_lib.impl&%0.map.)
  (forall ((A&. Dcr) (A& Type) (B&. Dcr) (B& Type) (self! Poly) (f! Poly)) (!
    (= (vstd!seq_lib.impl&%0.map.? A&. A& B&. B& self! f!) (vstd!seq.Seq.new.? B&. B& $
      (TYPE%fun%1. $ INT B&. B&) (I (vstd!seq.Seq.len.? A&. A& self!)) (Poly%fun%1. (mk_fun
        (%%lambda%%0 A&. A& self! (%Poly%fun%2. f!))
    ))))
    :pattern ((vstd!seq_lib.impl&%0.map.? A&. A& B&. B& self! f!))
    :qid internal_vstd!seq_lib.impl&__0.map.?_definition
    :skolemid skolem_internal_vstd!seq_lib.impl&__0.map.?_definition
))))
(assert
 (forall ((A&. Dcr) (A& Type) (B&. Dcr) (B& Type) (self! Poly) (f! Poly)) (!
   (=>
    (and
     (has_type self! (TYPE%vstd!seq.Seq. A&. A&))
     (has_type f! (TYPE%fun%2. $ INT A&. A& B&. B&))
    )
    (has_type (vstd!seq_lib.impl&%0.map.? A&. A& B&. B& self! f!) (TYPE%vstd!seq.Seq. B&.
      B&
   )))
   :pattern ((vstd!seq_lib.impl&%0.map.? A&. A& B&. B& self! f!))
   :qid internal_vstd!seq_lib.impl&__0.map.?_pre_post_definition
   :skolemid skolem_internal_vstd!seq_lib.impl&__0.map.?_pre_post_definition
)))
(assert
 (fuel_bool_default fuel%vstd!view.impl&%0.view.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!view.impl&%0.view.)
  (forall ((A&. Dcr) (A& Type) (self! Poly)) (!
    (=>
     (tr_bound%vstd!view.View. A&. A&)
     (= (vstd!view.View.view.? (REF A&.) A& self!) (vstd!view.View.view.? A&. A& self!))
    )
    :pattern ((vstd!view.View.view.? (REF A&.) A& self!))
    :qid internal_vstd!view.View.view.?_definition
    :skolemid skolem_internal_vstd!view.View.view.?_definition
))))
(assert
 (fuel_bool_default fuel%vstd!view.impl&%2.view.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!view.impl&%2.view.)
  (forall ((A&. Dcr) (A& Type) (self! Poly)) (!
    (=>
     (tr_bound%vstd!view.View. A&. A&)
     (= (vstd!view.View.view.? (BOX $ TYPE%alloc!alloc.Global. A&.) A& self!) (vstd!view.View.view.?
       A&. A& self!
    )))
    :pattern ((vstd!view.View.view.? (BOX $ TYPE%alloc!alloc.Global. A&.) A& self!))
    :qid internal_vstd!view.View.view.?_definition
    :skolemid skolem_internal_vstd!view.View.view.?_definition
))))
(assert
 (fuel_bool_default fuel%vstd!view.impl&%4.view.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!view.impl&%4.view.)
  (forall ((A&. Dcr) (A& Type) (self! Poly)) (!
    (=>
     (and
      (sized A&.)
      (tr_bound%vstd!view.View. A&. A&)
     )
     (= (vstd!view.View.view.? (RC $ TYPE%alloc!alloc.Global. A&.) A& self!) (vstd!view.View.view.?
       A&. A& self!
    )))
    :pattern ((vstd!view.View.view.? (RC $ TYPE%alloc!alloc.Global. A&.) A& self!))
    :qid internal_vstd!view.View.view.?_definition
    :skolemid skolem_internal_vstd!view.View.view.?_definition
))))
(assert
 (fuel_bool_default fuel%vstd!view.impl&%6.view.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!view.impl&%6.view.)
  (forall ((A&. Dcr) (A& Type) (self! Poly)) (!
    (=>
     (and
      (sized A&.)
      (tr_bound%vstd!view.View. A&. A&)
     )
     (= (vstd!view.View.view.? (ARC $ TYPE%alloc!alloc.Global. A&.) A& self!) (vstd!view.View.view.?
       A&. A& self!
    )))
    :pattern ((vstd!view.View.view.? (ARC $ TYPE%alloc!alloc.Global. A&.) A& self!))
    :qid internal_vstd!view.View.view.?_definition
    :skolemid skolem_internal_vstd!view.View.view.?_definition
))))
(assert
 (fuel_bool_default fuel%vstd!view.impl&%12.view.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!view.impl&%12.view.)
  (forall ((self! Poly)) (!
    (= (vstd!view.View.view.? $ TYPE%tuple%0. self!) self!)
    :pattern ((vstd!view.View.view.? $ TYPE%tuple%0. self!))
    :qid internal_vstd!view.View.view.?_definition
    :skolemid skolem_internal_vstd!view.View.view.?_definition
))))
(assert
 (fuel_bool_default fuel%vstd!view.impl&%14.view.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!view.impl&%14.view.)
  (forall ((self! Poly)) (!
    (= (vstd!view.View.view.? $ BOOL self!) self!)
    :pattern ((vstd!view.View.view.? $ BOOL self!))
    :qid internal_vstd!view.View.view.?_definition
    :skolemid skolem_internal_vstd!view.View.view.?_definition
))))
(assert
 (fuel_bool_default fuel%vstd!view.impl&%26.view.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!view.impl&%26.view.)
  (forall ((self! Poly)) (!
    (= (vstd!view.View.view.? $ USIZE self!) self!)
    :pattern ((vstd!view.View.view.? $ USIZE self!))
    :qid internal_vstd!view.View.view.?_definition
    :skolemid skolem_internal_vstd!view.View.view.?_definition
))))
(assert
 (fuel_bool_default fuel%vstd!view.impl&%34.view.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!view.impl&%34.view.)
  (forall ((self! Poly)) (!
    (= (vstd!view.View.view.? $ (SINT 64) self!) self!)
    :pattern ((vstd!view.View.view.? $ (SINT 64) self!))
    :qid internal_vstd!view.View.view.?_definition
    :skolemid skolem_internal_vstd!view.View.view.?_definition
))))
(assert
 (fuel_bool_default fuel%vstd!view.impl&%44.view.)
)
(assert
 (=>
  (fuel_bool fuel%vstd!view.impl&%44.view.)
  (forall ((A0&. Dcr) (A0& Type) (A1&. Dcr) (A1& Type) (self! Poly)) (!
    (=>
     (and
      (sized A0&.)
      (sized A1&.)
      (tr_bound%vstd!view.View. A0&. A0&)
      (tr_bound%vstd!view.View. A1&. A1&)
     )
     (= (vstd!view.View.view.? (DST A1&.) (TYPE%tuple%2. A0&. A0& A1&. A1&) self!) (Poly%tuple%2.
       (tuple%2./tuple%2 (vstd!view.View.view.? A0&. A0& (tuple%2./tuple%2/0 (%Poly%tuple%2.
           self!
         ))
        ) (vstd!view.View.view.? A1&. A1& (tuple%2./tuple%2/1 (%Poly%tuple%2. self!)))
    ))))
    :pattern ((vstd!view.View.view.? (DST A1&.) (TYPE%tuple%2. A0&. A0& A1&. A1&) self!))
    :qid internal_vstd!view.View.view.?_definition
    :skolemid skolem_internal_vstd!view.View.view.?_definition
))))
(push)
(declare-const s! Poly)
(declare-const tmp%1 Int)
(declare-const tmp%2 Poly)
(declare-const tmp%3 Int)
(declare-const decrease%init0 Int)
(assert
 fuel_defaults
)
(assert
 (has_type s! (TYPE%vstd!seq.Seq. $ INT))
)
(declare-const %%switch_label%%0 Bool)
(declare-const %%location_label%%0 Bool)
(assert
 (not (=>
   (= decrease%init0 (vstd!seq.Seq.len.? $ INT s!))
   (or
    (and
     (=>
      (= (vstd!seq.Seq.len.? $ INT s!) 0)
      (=>
       (= tmp%3 0)
       %%switch_label%%0
     ))
     (=>
      (not (= (vstd!seq.Seq.len.? $ INT s!) 0))
      (=>
       (= tmp%2 (vstd!seq.Seq.subrange.? $ INT s! (I 0) (I (Sub (vstd!seq.Seq.len.? $ INT s!)
           1
       ))))
       (and
        (=>
         %%location_label%%0
         (check_decrease_int (let
           ((s!$0 (%Poly%vstd!seq.Seq<int.>. tmp%2)))
           (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!$0))
          ) decrease%init0 false
        ))
        (=>
         (= tmp%1 (candidate!count_even.? (vstd!seq.Seq.subrange.? $ INT s! (I 0) (I (Sub (vstd!seq.Seq.len.?
               $ INT s!
              ) 1
         )))))
         (=>
          (= tmp%3 (Add tmp%1 (ite
             (= (EucMod (%I (vstd!seq.Seq.index.? $ INT s! (I (Sub (vstd!seq.Seq.len.? $ INT s!) 1))))
               2
              ) 0
             )
             1
             0
          )))
          %%switch_label%%0
    ))))))
    (not %%switch_label%%0)
))))
(set-option :rlimit 30000000)
(set-option :rlimit 0)
(pop)
(assert
 (fuel_bool_default fuel%candidate!count_even.)
)
(declare-const fuel_nat%candidate!count_even. Fuel)
(assert
 (forall ((s! Poly) (fuel% Fuel)) (!
   (= (candidate!rec%count_even.? s! fuel%) (candidate!rec%count_even.? s! zero))
   :pattern ((candidate!rec%count_even.? s! fuel%))
   :qid internal_candidate!count_even._fuel_to_zero_definition
   :skolemid skolem_internal_candidate!count_even._fuel_to_zero_definition
)))
(assert
 (forall ((s! Poly) (fuel% Fuel)) (!
   (=>
    (has_type s! (TYPE%vstd!seq.Seq. $ INT))
    (= (candidate!rec%count_even.? s! (succ fuel%)) (ite
      (= (vstd!seq.Seq.len.? $ INT s!) 0)
      0
      (Add (candidate!rec%count_even.? (vstd!seq.Seq.subrange.? $ INT s! (I 0) (I (Sub (vstd!seq.Seq.len.?
            $ INT s!
           ) 1
         ))
        ) fuel%
       ) (ite
        (= (EucMod (%I (vstd!seq.Seq.index.? $ INT s! (I (Sub (vstd!seq.Seq.len.? $ INT s!) 1))))
          2
         ) 0
        )
        1
        0
   )))))
   :pattern ((candidate!rec%count_even.? s! (succ fuel%)))
   :qid internal_candidate!count_even._fuel_to_body_definition
   :skolemid skolem_internal_candidate!count_even._fuel_to_body_definition
)))
(assert
 (=>
  (fuel_bool fuel%candidate!count_even.)
  (forall ((s! Poly)) (!
    (=>
     (has_type s! (TYPE%vstd!seq.Seq. $ INT))
     (= (candidate!count_even.? s!) (candidate!rec%count_even.? s! (succ fuel_nat%candidate!count_even.)))
    )
    :pattern ((candidate!count_even.? s!))
    :qid internal_candidate!count_even.?_definition
    :skolemid skolem_internal_candidate!count_even.?_definition
))))
(push)
(declare-const s! Poly)
(declare-const tmp%1 Int)
(declare-const tmp%2 Poly)
(declare-const tmp%3 Int)
(declare-const decrease%init0 Int)
(assert
 fuel_defaults
)
(assert
 (has_type s! (TYPE%vstd!seq.Seq. $ INT))
)
(declare-const %%switch_label%%0 Bool)
(declare-const %%location_label%%0 Bool)
(assert
 (not (=>
   (= decrease%init0 (vstd!seq.Seq.len.? $ INT s!))
   (or
    (and
     (=>
      (= (vstd!seq.Seq.len.? $ INT s!) 0)
      (=>
       (= tmp%3 0)
       %%switch_label%%0
     ))
     (=>
      (not (= (vstd!seq.Seq.len.? $ INT s!) 0))
      (=>
       (= tmp%2 (vstd!seq.Seq.subrange.? $ INT s! (I 0) (I (Sub (vstd!seq.Seq.len.? $ INT s!)
           1
       ))))
       (and
        (=>
         %%location_label%%0
         (check_decrease_int (let
           ((s!$0 (%Poly%vstd!seq.Seq<int.>. tmp%2)))
           (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!$0))
          ) decrease%init0 false
        ))
        (=>
         (= tmp%1 (candidate!count_odd.? (vstd!seq.Seq.subrange.? $ INT s! (I 0) (I (Sub (vstd!seq.Seq.len.?
               $ INT s!
              ) 1
         )))))
         (=>
          (= tmp%3 (Add tmp%1 (ite
             (not (= (EucMod (%I (vstd!seq.Seq.index.? $ INT s! (I (Sub (vstd!seq.Seq.len.? $ INT s!)
                    1
                 )))
                ) 2
               ) 0
             ))
             1
             0
          )))
          %%switch_label%%0
    ))))))
    (not %%switch_label%%0)
))))
(set-option :rlimit 30000000)
(set-option :rlimit 0)
(pop)
(assert
 (fuel_bool_default fuel%candidate!count_odd.)
)
(declare-const fuel_nat%candidate!count_odd. Fuel)
(assert
 (forall ((s! Poly) (fuel% Fuel)) (!
   (= (candidate!rec%count_odd.? s! fuel%) (candidate!rec%count_odd.? s! zero))
   :pattern ((candidate!rec%count_odd.? s! fuel%))
   :qid internal_candidate!count_odd._fuel_to_zero_definition
   :skolemid skolem_internal_candidate!count_odd._fuel_to_zero_definition
)))
(assert
 (forall ((s! Poly) (fuel% Fuel)) (!
   (=>
    (has_type s! (TYPE%vstd!seq.Seq. $ INT))
    (= (candidate!rec%count_odd.? s! (succ fuel%)) (ite
      (= (vstd!seq.Seq.len.? $ INT s!) 0)
      0
      (Add (candidate!rec%count_odd.? (vstd!seq.Seq.subrange.? $ INT s! (I 0) (I (Sub (vstd!seq.Seq.len.?
            $ INT s!
           ) 1
         ))
        ) fuel%
       ) (ite
        (not (= (EucMod (%I (vstd!seq.Seq.index.? $ INT s! (I (Sub (vstd!seq.Seq.len.? $ INT s!)
               1
            )))
           ) 2
          ) 0
        ))
        1
        0
   )))))
   :pattern ((candidate!rec%count_odd.? s! (succ fuel%)))
   :qid internal_candidate!count_odd._fuel_to_body_definition
   :skolemid skolem_internal_candidate!count_odd._fuel_to_body_definition
)))
(assert
 (=>
  (fuel_bool fuel%candidate!count_odd.)
  (forall ((s! Poly)) (!
    (=>
     (has_type s! (TYPE%vstd!seq.Seq. $ INT))
     (= (candidate!count_odd.? s!) (candidate!rec%count_odd.? s! (succ fuel_nat%candidate!count_odd.)))
    )
    :pattern ((candidate!count_odd.? s!))
    :qid internal_candidate!count_odd.?_definition
    :skolemid skolem_internal_candidate!count_odd.?_definition
))))
(assert
 (fuel_bool_default fuel%candidate!spec_min.)
)
(assert
 (=>
  (fuel_bool fuel%candidate!spec_min.)
  (forall ((x! Poly) (y! Poly)) (!
    (= (candidate!spec_min.? x! y!) (%I (ite
       (<= (%I x!) (%I y!))
       x!
       y!
    )))
    :pattern ((candidate!spec_min.? x! y!))
    :qid internal_candidate!spec_min.?_definition
    :skolemid skolem_internal_candidate!spec_min.?_definition
))))
(push)
(declare-const s! Poly)
(declare-const tmp%1 vstd!seq.Seq<int.>.)
(declare-const tmp%2 Poly)
(declare-const tmp%3 Poly)
(declare-const decrease%init0 Int)
(assert
 fuel_defaults
)
(assert
 (has_type s! (TYPE%vstd!seq.Seq. $ INT))
)
(declare-const %%switch_label%%0 Bool)
(declare-const %%location_label%%0 Bool)
(assert
 (not (=>
   (= decrease%init0 (vstd!seq.Seq.len.? $ INT s!))
   (or
    (and
     (=>
      (= (vstd!seq.Seq.len.? $ INT s!) 0)
      (=>
       (= tmp%3 (vstd!seq.Seq.empty.? $ INT))
       %%switch_label%%0
     ))
     (=>
      (not (= (vstd!seq.Seq.len.? $ INT s!) 0))
      (=>
       (= tmp%2 (vstd!seq.Seq.subrange.? $ INT s! (I 0) (I (Sub (vstd!seq.Seq.len.? $ INT s!)
           1
       ))))
       (and
        (=>
         %%location_label%%0
         (check_decrease_int (let
           ((s!$0 (%Poly%vstd!seq.Seq<int.>. tmp%2)))
           (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!$0))
          ) decrease%init0 false
        ))
        (=>
         (= tmp%1 (candidate!even_indices.? (vstd!seq.Seq.subrange.? $ INT s! (I 0) (I (Sub (vstd!seq.Seq.len.?
               $ INT s!
              ) 1
         )))))
         (=>
          (= tmp%3 (vstd!seq.Seq.add.? $ INT (Poly%vstd!seq.Seq<int.>. tmp%1) (ite
             (= (EucMod (%I (vstd!seq.Seq.index.? $ INT s! (I (Sub (vstd!seq.Seq.len.? $ INT s!) 1))))
               2
              ) 0
             )
             (vstd!seq.Seq.push.? $ INT (vstd!seq.Seq.empty.? $ INT) (I (Sub (vstd!seq.Seq.len.? $
                 INT s!
                ) 1
             )))
             (vstd!seq.Seq.empty.? $ INT)
          )))
          %%switch_label%%0
    ))))))
    (not %%switch_label%%0)
))))
(set-option :rlimit 30000000)
(set-option :rlimit 0)
(pop)
(assert
 (fuel_bool_default fuel%candidate!even_indices.)
)
(declare-const fuel_nat%candidate!even_indices. Fuel)
(assert
 (forall ((s! Poly) (fuel% Fuel)) (!
   (= (candidate!rec%even_indices.? s! fuel%) (candidate!rec%even_indices.? s! zero))
   :pattern ((candidate!rec%even_indices.? s! fuel%))
   :qid internal_candidate!even_indices._fuel_to_zero_definition
   :skolemid skolem_internal_candidate!even_indices._fuel_to_zero_definition
)))
(assert
 (forall ((s! Poly) (fuel% Fuel)) (!
   (=>
    (has_type s! (TYPE%vstd!seq.Seq. $ INT))
    (= (candidate!rec%even_indices.? s! (succ fuel%)) (%Poly%vstd!seq.Seq<int.>. (ite
       (= (vstd!seq.Seq.len.? $ INT s!) 0)
       (vstd!seq.Seq.empty.? $ INT)
       (vstd!seq.Seq.add.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!rec%even_indices.? (vstd!seq.Seq.subrange.?
           $ INT s! (I 0) (I (Sub (vstd!seq.Seq.len.? $ INT s!) 1))
          ) fuel%
         )
        ) (ite
         (= (EucMod (%I (vstd!seq.Seq.index.? $ INT s! (I (Sub (vstd!seq.Seq.len.? $ INT s!) 1))))
           2
          ) 0
         )
         (vstd!seq.Seq.push.? $ INT (vstd!seq.Seq.empty.? $ INT) (I (Sub (vstd!seq.Seq.len.? $
             INT s!
            ) 1
         )))
         (vstd!seq.Seq.empty.? $ INT)
   ))))))
   :pattern ((candidate!rec%even_indices.? s! (succ fuel%)))
   :qid internal_candidate!even_indices._fuel_to_body_definition
   :skolemid skolem_internal_candidate!even_indices._fuel_to_body_definition
)))
(assert
 (=>
  (fuel_bool fuel%candidate!even_indices.)
  (forall ((s! Poly)) (!
    (=>
     (has_type s! (TYPE%vstd!seq.Seq. $ INT))
     (= (candidate!even_indices.? s!) (candidate!rec%even_indices.? s! (succ fuel_nat%candidate!even_indices.)))
    )
    :pattern ((candidate!even_indices.? s!))
    :qid internal_candidate!even_indices.?_definition
    :skolemid skolem_internal_candidate!even_indices.?_definition
))))
(push)
(declare-const s! Poly)
(declare-const tmp%1 vstd!seq.Seq<int.>.)
(declare-const tmp%2 Poly)
(declare-const tmp%3 Poly)
(declare-const decrease%init0 Int)
(assert
 fuel_defaults
)
(assert
 (has_type s! (TYPE%vstd!seq.Seq. $ INT))
)
(declare-const %%switch_label%%0 Bool)
(declare-const %%location_label%%0 Bool)
(assert
 (not (=>
   (= decrease%init0 (vstd!seq.Seq.len.? $ INT s!))
   (or
    (and
     (=>
      (= (vstd!seq.Seq.len.? $ INT s!) 0)
      (=>
       (= tmp%3 (vstd!seq.Seq.empty.? $ INT))
       %%switch_label%%0
     ))
     (=>
      (not (= (vstd!seq.Seq.len.? $ INT s!) 0))
      (=>
       (= tmp%2 (vstd!seq.Seq.subrange.? $ INT s! (I 0) (I (Sub (vstd!seq.Seq.len.? $ INT s!)
           1
       ))))
       (and
        (=>
         %%location_label%%0
         (check_decrease_int (let
           ((s!$0 (%Poly%vstd!seq.Seq<int.>. tmp%2)))
           (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!$0))
          ) decrease%init0 false
        ))
        (=>
         (= tmp%1 (candidate!odd_indices.? (vstd!seq.Seq.subrange.? $ INT s! (I 0) (I (Sub (vstd!seq.Seq.len.?
               $ INT s!
              ) 1
         )))))
         (=>
          (= tmp%3 (vstd!seq.Seq.add.? $ INT (Poly%vstd!seq.Seq<int.>. tmp%1) (ite
             (not (= (EucMod (%I (vstd!seq.Seq.index.? $ INT s! (I (Sub (vstd!seq.Seq.len.? $ INT s!)
                    1
                 )))
                ) 2
               ) 0
             ))
             (vstd!seq.Seq.push.? $ INT (vstd!seq.Seq.empty.? $ INT) (I (Sub (vstd!seq.Seq.len.? $
                 INT s!
                ) 1
             )))
             (vstd!seq.Seq.empty.? $ INT)
          )))
          %%switch_label%%0
    ))))))
    (not %%switch_label%%0)
))))
(set-option :rlimit 30000000)
(set-option :rlimit 0)
(pop)
(assert
 (fuel_bool_default fuel%candidate!odd_indices.)
)
(declare-const fuel_nat%candidate!odd_indices. Fuel)
(assert
 (forall ((s! Poly) (fuel% Fuel)) (!
   (= (candidate!rec%odd_indices.? s! fuel%) (candidate!rec%odd_indices.? s! zero))
   :pattern ((candidate!rec%odd_indices.? s! fuel%))
   :qid internal_candidate!odd_indices._fuel_to_zero_definition
   :skolemid skolem_internal_candidate!odd_indices._fuel_to_zero_definition
)))
(assert
 (forall ((s! Poly) (fuel% Fuel)) (!
   (=>
    (has_type s! (TYPE%vstd!seq.Seq. $ INT))
    (= (candidate!rec%odd_indices.? s! (succ fuel%)) (%Poly%vstd!seq.Seq<int.>. (ite
       (= (vstd!seq.Seq.len.? $ INT s!) 0)
       (vstd!seq.Seq.empty.? $ INT)
       (vstd!seq.Seq.add.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!rec%odd_indices.? (vstd!seq.Seq.subrange.?
           $ INT s! (I 0) (I (Sub (vstd!seq.Seq.len.? $ INT s!) 1))
          ) fuel%
         )
        ) (ite
         (not (= (EucMod (%I (vstd!seq.Seq.index.? $ INT s! (I (Sub (vstd!seq.Seq.len.? $ INT s!)
                1
             )))
            ) 2
           ) 0
         ))
         (vstd!seq.Seq.push.? $ INT (vstd!seq.Seq.empty.? $ INT) (I (Sub (vstd!seq.Seq.len.? $
             INT s!
            ) 1
         )))
         (vstd!seq.Seq.empty.? $ INT)
   ))))))
   :pattern ((candidate!rec%odd_indices.? s! (succ fuel%)))
   :qid internal_candidate!odd_indices._fuel_to_body_definition
   :skolemid skolem_internal_candidate!odd_indices._fuel_to_body_definition
)))
(assert
 (=>
  (fuel_bool fuel%candidate!odd_indices.)
  (forall ((s! Poly)) (!
    (=>
     (has_type s! (TYPE%vstd!seq.Seq. $ INT))
     (= (candidate!odd_indices.? s!) (candidate!rec%odd_indices.? s! (succ fuel_nat%candidate!odd_indices.)))
    )
    :pattern ((candidate!odd_indices.? s!))
    :qid internal_candidate!odd_indices.?_definition
    :skolemid skolem_internal_candidate!odd_indices.?_definition
))))
(push)
(declare-const xs! Poly)
(declare-const ys! Poly)
(declare-const tmp%1 vstd!seq.Seq<tuple%2<int./int.>.>.)
(declare-const tmp%2 Poly)
(declare-const tmp%3 Poly)
(declare-const tmp%4 Poly)
(declare-const tmp%5 Poly)
(declare-const decrease%init0 Int)
(assert
 fuel_defaults
)
(assert
 (has_type xs! (TYPE%vstd!seq.Seq. $ INT))
)
(assert
 (has_type ys! (TYPE%vstd!seq.Seq. $ INT))
)
(declare-const %%switch_label%%0 Bool)
(declare-const %%location_label%%0 Bool)
(assert
 (not (=>
   (= decrease%init0 (vstd!seq.Seq.len.? $ INT xs!))
   (or
    (and
     (=>
      (or
       (= (vstd!seq.Seq.len.? $ INT xs!) 0)
       (= (vstd!seq.Seq.len.? $ INT ys!) 0)
      )
      (=>
       (= tmp%5 (vstd!seq.Seq.empty.? (DST $) (TYPE%tuple%2. $ INT $ INT)))
       %%switch_label%%0
     ))
     (=>
      (not (or
        (= (vstd!seq.Seq.len.? $ INT xs!) 0)
        (= (vstd!seq.Seq.len.? $ INT ys!) 0)
      ))
      (=>
       (= tmp%4 (vstd!seq.Seq.push.? (DST $) (TYPE%tuple%2. $ INT $ INT) (vstd!seq.Seq.empty.?
          (DST $) (TYPE%tuple%2. $ INT $ INT)
         ) (Poly%tuple%2. (tuple%2./tuple%2 (vstd!seq.Seq.index.? $ INT xs! (I 0)) (vstd!seq.Seq.index.?
            $ INT ys! (I 0)
       )))))
       (=>
        (= tmp%2 (vstd!seq.Seq.subrange.? $ INT xs! (I 1) (I (vstd!seq.Seq.len.? $ INT xs!))))
        (=>
         (= tmp%3 (vstd!seq.Seq.subrange.? $ INT ys! (I 1) (I (vstd!seq.Seq.len.? $ INT ys!))))
         (and
          (=>
           %%location_label%%0
           (check_decrease_int (let
             ((xs!$0 (%Poly%vstd!seq.Seq<int.>. tmp%2)) (ys!$1 (%Poly%vstd!seq.Seq<int.>. tmp%3)))
             (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. xs!$0))
            ) decrease%init0 false
          ))
          (=>
           (= tmp%1 (candidate!zip.? (vstd!seq.Seq.subrange.? $ INT xs! (I 1) (I (vstd!seq.Seq.len.?
                $ INT xs!
              ))
             ) (vstd!seq.Seq.subrange.? $ INT ys! (I 1) (I (vstd!seq.Seq.len.? $ INT ys!)))
           ))
           (=>
            (= tmp%5 (vstd!seq.Seq.add.? (DST $) (TYPE%tuple%2. $ INT $ INT) tmp%4 (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
               tmp%1
            )))
            %%switch_label%%0
    ))))))))
    (not %%switch_label%%0)
))))
(set-option :rlimit 30000000)
(set-option :rlimit 0)
(pop)
(assert
 (fuel_bool_default fuel%candidate!zip.)
)
(declare-const fuel_nat%candidate!zip. Fuel)
(assert
 (forall ((xs! Poly) (ys! Poly) (fuel% Fuel)) (!
   (= (candidate!rec%zip.? xs! ys! fuel%) (candidate!rec%zip.? xs! ys! zero))
   :pattern ((candidate!rec%zip.? xs! ys! fuel%))
   :qid internal_candidate!zip._fuel_to_zero_definition
   :skolemid skolem_internal_candidate!zip._fuel_to_zero_definition
)))
(assert
 (forall ((xs! Poly) (ys! Poly) (fuel% Fuel)) (!
   (=>
    (and
     (has_type xs! (TYPE%vstd!seq.Seq. $ INT))
     (has_type ys! (TYPE%vstd!seq.Seq. $ INT))
    )
    (= (candidate!rec%zip.? xs! ys! (succ fuel%)) (%Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
      (ite
       (or
        (= (vstd!seq.Seq.len.? $ INT xs!) 0)
        (= (vstd!seq.Seq.len.? $ INT ys!) 0)
       )
       (vstd!seq.Seq.empty.? (DST $) (TYPE%tuple%2. $ INT $ INT))
       (vstd!seq.Seq.add.? (DST $) (TYPE%tuple%2. $ INT $ INT) (vstd!seq.Seq.push.? (DST $)
         (TYPE%tuple%2. $ INT $ INT) (vstd!seq.Seq.empty.? (DST $) (TYPE%tuple%2. $ INT $ INT))
         (Poly%tuple%2. (tuple%2./tuple%2 (vstd!seq.Seq.index.? $ INT xs! (I 0)) (vstd!seq.Seq.index.?
            $ INT ys! (I 0)
         )))
        ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (candidate!rec%zip.? (vstd!seq.Seq.subrange.?
           $ INT xs! (I 1) (I (vstd!seq.Seq.len.? $ INT xs!))
          ) (vstd!seq.Seq.subrange.? $ INT ys! (I 1) (I (vstd!seq.Seq.len.? $ INT ys!))) fuel%
   )))))))
   :pattern ((candidate!rec%zip.? xs! ys! (succ fuel%)))
   :qid internal_candidate!zip._fuel_to_body_definition
   :skolemid skolem_internal_candidate!zip._fuel_to_body_definition
)))
(assert
 (=>
  (fuel_bool fuel%candidate!zip.)
  (forall ((xs! Poly) (ys! Poly)) (!
    (=>
     (and
      (has_type xs! (TYPE%vstd!seq.Seq. $ INT))
      (has_type ys! (TYPE%vstd!seq.Seq. $ INT))
     )
     (= (candidate!zip.? xs! ys!) (candidate!rec%zip.? xs! ys! (succ fuel_nat%candidate!zip.)))
    )
    :pattern ((candidate!zip.? xs! ys!))
    :qid internal_candidate!zip.?_definition
    :skolemid skolem_internal_candidate!zip.?_definition
))))
(assert
 (fuel_bool_default fuel%candidate!is_valid_matching.)
)
(assert
 (=>
  (fuel_bool fuel%candidate!is_valid_matching.)
  (forall ((a! Poly) (b! Poly) (m! Poly)) (!
    (= (candidate!is_valid_matching.? a! b! m!) (and
      (and
       (forall ((k$ Poly)) (!
         (=>
          (has_type k$ INT)
          (=>
           (let
            ((tmp%%$ 0))
            (let
             ((tmp%%$1 (%I k$)))
             (let
              ((tmp%%$2 (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) m!)))
              (and
               (<= tmp%%$ tmp%%$1)
               (< tmp%%$1 tmp%%$2)
           ))))
           (and
            (and
             (let
              ((tmp%%$ 0))
              (let
               ((tmp%%$4 (%I (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                      $ INT $ INT
                     ) m! k$
               ))))))
               (let
                ((tmp%%$5 (vstd!seq.Seq.len.? $ INT a!)))
                (and
                 (<= tmp%%$ tmp%%$4)
                 (< tmp%%$4 tmp%%$5)
             ))))
             (let
              ((tmp%%$ 0))
              (let
               ((tmp%%$7 (%I (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                      $ INT $ INT
                     ) m! k$
               ))))))
               (let
                ((tmp%%$8 (vstd!seq.Seq.len.? $ INT b!)))
                (and
                 (<= tmp%%$ tmp%%$7)
                 (< tmp%%$7 tmp%%$8)
            )))))
            (= (EucMod (Add (%I (vstd!seq.Seq.index.? $ INT a! (tuple%2./tuple%2/0 (%Poly%tuple%2. (
                    vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) m! k$
                ))))
               ) (%I (vstd!seq.Seq.index.? $ INT b! (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.?
                    (DST $) (TYPE%tuple%2. $ INT $ INT) m! k$
               )))))
              ) 2
             ) 1
         ))))
         :pattern ((tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
              $ INT $ INT
             ) m! k$
         ))))
         :qid user_candidate__is_valid_matching_23
         :skolemid skolem_user_candidate__is_valid_matching_23
       ))
       (forall ((i$ Poly) (j$ Poly)) (!
         (=>
          (and
           (has_type i$ INT)
           (has_type j$ INT)
          )
          (=>
           (let
            ((tmp%%$ 0))
            (let
             ((tmp%%$10 (%I i$)))
             (let
              ((tmp%%$11 (%I j$)))
              (let
               ((tmp%%$12 (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) m!)))
               (and
                (and
                 (<= tmp%%$ tmp%%$10)
                 (< tmp%%$10 tmp%%$11)
                )
                (< tmp%%$11 tmp%%$12)
           )))))
           (not (= (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                 $ INT $ INT
                ) m! i$
              ))
             ) (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                 INT $ INT
                ) m! j$
         )))))))
         :pattern ((tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
              $ INT $ INT
             ) m! i$
           ))
          ) (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
              INT $ INT
             ) m! j$
         ))))
         :qid user_candidate__is_valid_matching_24
         :skolemid skolem_user_candidate__is_valid_matching_24
      )))
      (forall ((i$ Poly) (j$ Poly)) (!
        (=>
         (and
          (has_type i$ INT)
          (has_type j$ INT)
         )
         (=>
          (let
           ((tmp%%$ 0))
           (let
            ((tmp%%$14 (%I i$)))
            (let
             ((tmp%%$15 (%I j$)))
             (let
              ((tmp%%$16 (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) m!)))
              (and
               (and
                (<= tmp%%$ tmp%%$14)
                (< tmp%%$14 tmp%%$15)
               )
               (< tmp%%$15 tmp%%$16)
          )))))
          (not (= (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                $ INT $ INT
               ) m! i$
             ))
            ) (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                INT $ INT
               ) m! j$
        )))))))
        :pattern ((tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
             $ INT $ INT
            ) m! i$
          ))
         ) (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
             INT $ INT
            ) m! j$
        ))))
        :qid user_candidate__is_valid_matching_25
        :skolemid skolem_user_candidate__is_valid_matching_25
    ))))
    :pattern ((candidate!is_valid_matching.? a! b! m!))
    :qid internal_candidate!is_valid_matching.?_definition
    :skolemid skolem_internal_candidate!is_valid_matching.?_definition
))))
(assert
 (fuel_bool_default fuel%candidate!witness_matching.)
)
(assert
 (=>
  (fuel_bool fuel%candidate!witness_matching.)
  (forall ((a! Poly) (b! Poly)) (!
    (= (candidate!witness_matching.? a! b!) (%Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (
       vstd!seq.Seq.add.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
        (candidate!zip.? (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.? a!)) (Poly%vstd!seq.Seq<int.>.
          (candidate!odd_indices.? b!)
        ))
       ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (candidate!zip.? (Poly%vstd!seq.Seq<int.>.
          (candidate!odd_indices.? a!)
         ) (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.? b!))
    )))))
    :pattern ((candidate!witness_matching.? a! b!))
    :qid internal_candidate!witness_matching.?_definition
    :skolemid skolem_internal_candidate!witness_matching.?_definition
))))
(assert
 (fuel_bool_default fuel%candidate!matching_upper_bound.)
)
(assert
 (=>
  (fuel_bool fuel%candidate!matching_upper_bound.)
  (forall ((a! Poly) (b! Poly)) (!
    (= (candidate!matching_upper_bound.? a! b!) (Add (candidate!spec_min.? (I (candidate!count_even.?
         a!
        )
       ) (I (candidate!count_odd.? b!))
      ) (candidate!spec_min.? (I (candidate!count_odd.? a!)) (I (candidate!count_even.? b!)))
    ))
    :pattern ((candidate!matching_upper_bound.? a! b!))
    :qid internal_candidate!matching_upper_bound.?_definition
    :skolemid skolem_internal_candidate!matching_upper_bound.?_definition
))))
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (=>
    (tr_bound%vstd!view.View. A&. A&)
    (tr_bound%vstd!view.View. (REF A&.) A&)
   )
   :pattern ((tr_bound%vstd!view.View. (REF A&.) A&))
   :qid internal_vstd__view__impl&__0_trait_impl_definition
   :skolemid skolem_internal_vstd__view__impl&__0_trait_impl_definition
)))
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (=>
    (tr_bound%vstd!view.View. A&. A&)
    (tr_bound%vstd!view.View. (BOX $ TYPE%alloc!alloc.Global. A&.) A&)
   )
   :pattern ((tr_bound%vstd!view.View. (BOX $ TYPE%alloc!alloc.Global. A&.) A&))
   :qid internal_vstd__view__impl&__2_trait_impl_definition
   :skolemid skolem_internal_vstd__view__impl&__2_trait_impl_definition
)))
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (=>
    (and
     (sized A&.)
     (tr_bound%vstd!view.View. A&. A&)
    )
    (tr_bound%vstd!view.View. (RC $ TYPE%alloc!alloc.Global. A&.) A&)
   )
   :pattern ((tr_bound%vstd!view.View. (RC $ TYPE%alloc!alloc.Global. A&.) A&))
   :qid internal_vstd__view__impl&__4_trait_impl_definition
   :skolemid skolem_internal_vstd__view__impl&__4_trait_impl_definition
)))
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (=>
    (and
     (sized A&.)
     (tr_bound%vstd!view.View. A&. A&)
    )
    (tr_bound%vstd!view.View. (ARC $ TYPE%alloc!alloc.Global. A&.) A&)
   )
   :pattern ((tr_bound%vstd!view.View. (ARC $ TYPE%alloc!alloc.Global. A&.) A&))
   :qid internal_vstd__view__impl&__6_trait_impl_definition
   :skolemid skolem_internal_vstd__view__impl&__6_trait_impl_definition
)))
(assert
 (tr_bound%vstd!view.View. $ TYPE%tuple%0.)
)
(assert
 (tr_bound%vstd!view.View. $ BOOL)
)
(assert
 (tr_bound%vstd!view.View. $ USIZE)
)
(assert
 (tr_bound%vstd!view.View. $ (SINT 64))
)
(assert
 (forall ((A0&. Dcr) (A0& Type) (A1&. Dcr) (A1& Type)) (!
   (=>
    (and
     (sized A0&.)
     (sized A1&.)
     (tr_bound%vstd!view.View. A0&. A0&)
     (tr_bound%vstd!view.View. A1&. A1&)
    )
    (tr_bound%vstd!view.View. (DST A1&.) (TYPE%tuple%2. A0&. A0& A1&. A1&))
   )
   :pattern ((tr_bound%vstd!view.View. (DST A1&.) (TYPE%tuple%2. A0&. A0& A1&. A1&)))
   :qid internal_vstd__view__impl&__44_trait_impl_definition
   :skolemid skolem_internal_vstd__view__impl&__44_trait_impl_definition
)))
(assert
 (tr_bound%core!ops.arith.Rem. $ USIZE $ USIZE)
)
(assert
 (tr_bound%vstd!std_specs.ops.RemSpec. $ USIZE $ USIZE)
)
(assert
 (tr_bound%core!ops.arith.Rem. $ (SINT 64) $ (SINT 64))
)
(assert
 (tr_bound%vstd!std_specs.ops.RemSpec. $ (SINT 64) $ (SINT 64))
)
(assert
 (tr_bound%core!ops.arith.Rem. $ USIZE (REF $) USIZE)
)
(assert
 (tr_bound%core!ops.arith.Rem. (REF $) USIZE $ USIZE)
)
(assert
 (tr_bound%core!ops.arith.Rem. (REF $) USIZE (REF $) USIZE)
)
(assert
 (tr_bound%core!ops.arith.Rem. (REF $) (SINT 64) $ (SINT 64))
)
(assert
 (tr_bound%core!ops.arith.Rem. (REF $) (SINT 64) (REF $) (SINT 64))
)
(assert
 (tr_bound%core!ops.arith.Rem. $ (SINT 64) (REF $) (SINT 64))
)
(assert
 (forall ((A&. Dcr) (A& Type)) (!
   (=>
    (tr_bound%core!alloc.Allocator. A&. A&)
    (tr_bound%core!alloc.Allocator. (REF A&.) A&)
   )
   :pattern ((tr_bound%core!alloc.Allocator. (REF A&.) A&))
   :qid internal_core__alloc__impl&__2_trait_impl_definition
   :skolemid skolem_internal_core__alloc__impl&__2_trait_impl_definition
)))
(assert
 (forall ((Rhs&. Dcr) (Rhs& Type) (VERUS_SPEC__A&. Dcr) (VERUS_SPEC__A& Type)) (!
   (=>
    (and
     (sized Rhs&.)
     (tr_bound%core!ops.arith.Rem. VERUS_SPEC__A&. VERUS_SPEC__A& Rhs&. Rhs&)
    )
    (tr_bound%vstd!std_specs.ops.RemSpec. VERUS_SPEC__A&. VERUS_SPEC__A& Rhs&. Rhs&)
   )
   :pattern ((tr_bound%vstd!std_specs.ops.RemSpec. VERUS_SPEC__A&. VERUS_SPEC__A& Rhs&.
     Rhs&
   ))
   :qid internal_vstd__std_specs__ops__impl&__145_trait_impl_definition
   :skolemid skolem_internal_vstd__std_specs__ops__impl&__145_trait_impl_definition
)))
(declare-fun ens%candidate!even_indices_properties. (vstd!seq.Seq<int.>.) Bool)
(assert
 (forall ((s! vstd!seq.Seq<int.>.)) (!
   (= (ens%candidate!even_indices_properties. s!) (and
     (= (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.? (Poly%vstd!seq.Seq<int.>.
          s!
       )))
      ) (candidate!count_even.? (Poly%vstd!seq.Seq<int.>. s!))
     )
     (forall ((k$ Poly)) (!
       (=>
        (has_type k$ INT)
        (=>
         (let
          ((tmp%%$ 0))
          (let
           ((tmp%%$1 (%I k$)))
           (let
            ((tmp%%$2 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
                 (Poly%vstd!seq.Seq<int.>. s!)
            )))))
            (and
             (<= tmp%%$ tmp%%$1)
             (< tmp%%$1 tmp%%$2)
         ))))
         (let
          ((tmp%%$ 0))
          (let
           ((tmp%%$4 (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
                 (Poly%vstd!seq.Seq<int.>. s!)
                )
               ) k$
           ))))
           (let
            ((tmp%%$5 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!))))
            (and
             (<= tmp%%$ tmp%%$4)
             (< tmp%%$4 tmp%%$5)
       ))))))
       :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
           (Poly%vstd!seq.Seq<int.>. s!)
          )
         ) k$
       ))
       :qid user_candidate__even_indices_properties_26
       :skolemid skolem_user_candidate__even_indices_properties_26
     ))
     (forall ((k$ Poly)) (!
       (=>
        (has_type k$ INT)
        (=>
         (let
          ((tmp%%$ 0))
          (let
           ((tmp%%$1 (%I k$)))
           (let
            ((tmp%%$2 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
                 (Poly%vstd!seq.Seq<int.>. s!)
            )))))
            (and
             (<= tmp%%$ tmp%%$1)
             (< tmp%%$1 tmp%%$2)
         ))))
         (= (EucMod (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
              $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.? (Poly%vstd!seq.Seq<int.>.
                 s!
               ))
              ) k$
            ))
           ) 2
          ) 0
       )))
       :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
          $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.? (Poly%vstd!seq.Seq<int.>.
             s!
           ))
          ) k$
       )))
       :qid user_candidate__even_indices_properties_27
       :skolemid skolem_user_candidate__even_indices_properties_27
     ))
     (forall ((i$ Poly) (j$ Poly)) (!
       (=>
        (and
         (has_type i$ INT)
         (has_type j$ INT)
        )
        (=>
         (let
          ((tmp%%$ 0))
          (let
           ((tmp%%$1 (%I i$)))
           (let
            ((tmp%%$2 (%I j$)))
            (let
             ((tmp%%$3 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
                  (Poly%vstd!seq.Seq<int.>. s!)
             )))))
             (and
              (and
               (<= tmp%%$ tmp%%$1)
               (< tmp%%$1 tmp%%$2)
              )
              (< tmp%%$2 tmp%%$3)
         )))))
         (< (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
              (Poly%vstd!seq.Seq<int.>. s!)
             )
            ) i$
           )
          ) (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
              (Poly%vstd!seq.Seq<int.>. s!)
             )
            ) j$
       )))))
       :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
           (Poly%vstd!seq.Seq<int.>. s!)
          )
         ) i$
        ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.? (Poly%vstd!seq.Seq<int.>.
            s!
          ))
         ) j$
       ))
       :qid user_candidate__even_indices_properties_28
       :skolemid skolem_user_candidate__even_indices_properties_28
   ))))
   :pattern ((ens%candidate!even_indices_properties. s!))
   :qid internal_ens__candidate!even_indices_properties._definition
   :skolemid skolem_internal_ens__candidate!even_indices_properties._definition
)))
(push)
(declare-const s! vstd!seq.Seq<int.>.)
(declare-const k@ Poly)
(declare-const tmp%1 Bool)
(declare-const prefix@ vstd!seq.Seq<int.>.)
(declare-const ei_prefix@ vstd!seq.Seq<int.>.)
(declare-const decrease%init0 Int)
(assert
 fuel_defaults
)
(declare-const %%switch_label%%0 Bool)
(declare-const %%location_label%%0 Bool)
(declare-const %%location_label%%1 Bool)
(declare-const %%location_label%%2 Bool)
(declare-const %%location_label%%3 Bool)
(declare-const %%location_label%%4 Bool)
(declare-const %%location_label%%5 Bool)
(declare-const %%location_label%%6 Bool)
(assert
 (not (=>
   (= decrease%init0 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!)))
   (or
    (and
     (=>
      (> (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!)) 0)
      (=>
       (= prefix@ (%Poly%vstd!seq.Seq<int.>. (vstd!seq.Seq.subrange.? $ INT (Poly%vstd!seq.Seq<int.>.
           s!
          ) (I 0) (I (Sub (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!)) 1))
       )))
       (and
        (=>
         %%location_label%%0
         (check_decrease_int (let
           ((s!$0 prefix@))
           (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!$0))
          ) decrease%init0 false
        ))
        (=>
         (ens%candidate!even_indices_properties. prefix@)
         (=>
          (= ei_prefix@ (candidate!even_indices.? (Poly%vstd!seq.Seq<int.>. prefix@)))
          (and
           (=>
            (has_type k@ INT)
            (=>
             (let
              ((tmp%%$ 0))
              (let
               ((tmp%%$1 (%I k@)))
               (let
                ((tmp%%$2 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. ei_prefix@))))
                (and
                 (<= tmp%%$ tmp%%$1)
                 (< tmp%%$1 tmp%%$2)
             ))))
             (=>
              (= tmp%1 (= (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. prefix@) (vstd!seq.Seq.index.?
                  $ INT (Poly%vstd!seq.Seq<int.>. ei_prefix@) k@
                 )
                ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.? $
                  INT (Poly%vstd!seq.Seq<int.>. ei_prefix@) k@
              ))))
              (and
               (=>
                %%location_label%%1
                tmp%1
               )
               (=>
                tmp%1
                (=>
                 %%location_label%%2
                 (= (EucMod (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
                      $ INT (Poly%vstd!seq.Seq<int.>. ei_prefix@) k@
                    ))
                   ) 2
                  ) 0
           )))))))
           (=>
            (forall ((k$ Poly)) (!
              (=>
               (has_type k$ INT)
               (=>
                (let
                 ((tmp%%$ 0))
                 (let
                  ((tmp%%$4 (%I k$)))
                  (let
                   ((tmp%%$5 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. ei_prefix@))))
                   (and
                    (<= tmp%%$ tmp%%$4)
                    (< tmp%%$4 tmp%%$5)
                ))))
                (= (EucMod (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
                     $ INT (Poly%vstd!seq.Seq<int.>. ei_prefix@) k$
                   ))
                  ) 2
                 ) 0
              )))
              :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
                 $ INT (Poly%vstd!seq.Seq<int.>. ei_prefix@) k$
              )))
              :qid user_candidate__even_indices_properties_32
              :skolemid skolem_user_candidate__even_indices_properties_32
            ))
            %%switch_label%%0
     )))))))
     (=>
      (not (> (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!)) 0))
      %%switch_label%%0
    ))
    (and
     (not %%switch_label%%0)
     (and
      (=>
       %%location_label%%3
       (= (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.? (Poly%vstd!seq.Seq<int.>.
            s!
         )))
        ) (candidate!count_even.? (Poly%vstd!seq.Seq<int.>. s!))
      ))
      (and
       (=>
        %%location_label%%4
        (forall ((k$ Poly)) (!
          (=>
           (has_type k$ INT)
           (=>
            (let
             ((tmp%%$ 0))
             (let
              ((tmp%%$1 (%I k$)))
              (let
               ((tmp%%$2 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
                    (Poly%vstd!seq.Seq<int.>. s!)
               )))))
               (and
                (<= tmp%%$ tmp%%$1)
                (< tmp%%$1 tmp%%$2)
            ))))
            (let
             ((tmp%%$ 0))
             (let
              ((tmp%%$4 (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
                    (Poly%vstd!seq.Seq<int.>. s!)
                   )
                  ) k$
              ))))
              (let
               ((tmp%%$5 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!))))
               (and
                (<= tmp%%$ tmp%%$4)
                (< tmp%%$4 tmp%%$5)
          ))))))
          :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
              (Poly%vstd!seq.Seq<int.>. s!)
             )
            ) k$
          ))
          :qid user_candidate__even_indices_properties_29
          :skolemid skolem_user_candidate__even_indices_properties_29
       )))
       (and
        (=>
         %%location_label%%5
         (forall ((k$ Poly)) (!
           (=>
            (has_type k$ INT)
            (=>
             (let
              ((tmp%%$ 0))
              (let
               ((tmp%%$1 (%I k$)))
               (let
                ((tmp%%$2 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
                     (Poly%vstd!seq.Seq<int.>. s!)
                )))))
                (and
                 (<= tmp%%$ tmp%%$1)
                 (< tmp%%$1 tmp%%$2)
             ))))
             (= (EucMod (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
                  $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.? (Poly%vstd!seq.Seq<int.>.
                     s!
                   ))
                  ) k$
                ))
               ) 2
              ) 0
           )))
           :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
              $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.? (Poly%vstd!seq.Seq<int.>.
                 s!
               ))
              ) k$
           )))
           :qid user_candidate__even_indices_properties_30
           :skolemid skolem_user_candidate__even_indices_properties_30
        )))
        (=>
         %%location_label%%6
         (forall ((i$ Poly) (j$ Poly)) (!
           (=>
            (and
             (has_type i$ INT)
             (has_type j$ INT)
            )
            (=>
             (let
              ((tmp%%$ 0))
              (let
               ((tmp%%$1 (%I i$)))
               (let
                ((tmp%%$2 (%I j$)))
                (let
                 ((tmp%%$3 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
                      (Poly%vstd!seq.Seq<int.>. s!)
                 )))))
                 (and
                  (and
                   (<= tmp%%$ tmp%%$1)
                   (< tmp%%$1 tmp%%$2)
                  )
                  (< tmp%%$2 tmp%%$3)
             )))))
             (< (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
                  (Poly%vstd!seq.Seq<int.>. s!)
                 )
                ) i$
               )
              ) (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
                  (Poly%vstd!seq.Seq<int.>. s!)
                 )
                ) j$
           )))))
           :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.?
               (Poly%vstd!seq.Seq<int.>. s!)
              )
             ) i$
            ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!even_indices.? (Poly%vstd!seq.Seq<int.>.
                s!
              ))
             ) j$
           ))
           :qid user_candidate__even_indices_properties_31
           :skolemid skolem_user_candidate__even_indices_properties_31
)))))))))))
(set-option :rlimit 30000000)
(set-option :rlimit 0)
(pop)
(declare-fun ens%candidate!odd_indices_properties. (vstd!seq.Seq<int.>.) Bool)
(assert
 (forall ((s! vstd!seq.Seq<int.>.)) (!
   (= (ens%candidate!odd_indices_properties. s!) (and
     (= (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.? (Poly%vstd!seq.Seq<int.>.
          s!
       )))
      ) (candidate!count_odd.? (Poly%vstd!seq.Seq<int.>. s!))
     )
     (forall ((k$ Poly)) (!
       (=>
        (has_type k$ INT)
        (=>
         (let
          ((tmp%%$ 0))
          (let
           ((tmp%%$1 (%I k$)))
           (let
            ((tmp%%$2 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
                 (Poly%vstd!seq.Seq<int.>. s!)
            )))))
            (and
             (<= tmp%%$ tmp%%$1)
             (< tmp%%$1 tmp%%$2)
         ))))
         (let
          ((tmp%%$ 0))
          (let
           ((tmp%%$4 (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
                 (Poly%vstd!seq.Seq<int.>. s!)
                )
               ) k$
           ))))
           (let
            ((tmp%%$5 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!))))
            (and
             (<= tmp%%$ tmp%%$4)
             (< tmp%%$4 tmp%%$5)
       ))))))
       :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
           (Poly%vstd!seq.Seq<int.>. s!)
          )
         ) k$
       ))
       :qid user_candidate__odd_indices_properties_33
       :skolemid skolem_user_candidate__odd_indices_properties_33
     ))
     (forall ((k$ Poly)) (!
       (=>
        (has_type k$ INT)
        (=>
         (let
          ((tmp%%$ 0))
          (let
           ((tmp%%$1 (%I k$)))
           (let
            ((tmp%%$2 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
                 (Poly%vstd!seq.Seq<int.>. s!)
            )))))
            (and
             (<= tmp%%$ tmp%%$1)
             (< tmp%%$1 tmp%%$2)
         ))))
         (not (= (EucMod (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
               $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.? (Poly%vstd!seq.Seq<int.>. s!)))
               k$
             ))
            ) 2
           ) 0
       ))))
       :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
          $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.? (Poly%vstd!seq.Seq<int.>. s!)))
          k$
       )))
       :qid user_candidate__odd_indices_properties_34
       :skolemid skolem_user_candidate__odd_indices_properties_34
     ))
     (forall ((i$ Poly) (j$ Poly)) (!
       (=>
        (and
         (has_type i$ INT)
         (has_type j$ INT)
        )
        (=>
         (let
          ((tmp%%$ 0))
          (let
           ((tmp%%$1 (%I i$)))
           (let
            ((tmp%%$2 (%I j$)))
            (let
             ((tmp%%$3 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
                  (Poly%vstd!seq.Seq<int.>. s!)
             )))))
             (and
              (and
               (<= tmp%%$ tmp%%$1)
               (< tmp%%$1 tmp%%$2)
              )
              (< tmp%%$2 tmp%%$3)
         )))))
         (< (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
              (Poly%vstd!seq.Seq<int.>. s!)
             )
            ) i$
           )
          ) (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
              (Poly%vstd!seq.Seq<int.>. s!)
             )
            ) j$
       )))))
       :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
           (Poly%vstd!seq.Seq<int.>. s!)
          )
         ) i$
        ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.? (Poly%vstd!seq.Seq<int.>.
            s!
          ))
         ) j$
       ))
       :qid user_candidate__odd_indices_properties_35
       :skolemid skolem_user_candidate__odd_indices_properties_35
   ))))
   :pattern ((ens%candidate!odd_indices_properties. s!))
   :qid internal_ens__candidate!odd_indices_properties._definition
   :skolemid skolem_internal_ens__candidate!odd_indices_properties._definition
)))
(push)
(declare-const s! vstd!seq.Seq<int.>.)
(declare-const k@ Poly)
(declare-const tmp%1 Bool)
(declare-const prefix@ vstd!seq.Seq<int.>.)
(declare-const oi_prefix@ vstd!seq.Seq<int.>.)
(declare-const decrease%init0 Int)
(assert
 fuel_defaults
)
(declare-const %%switch_label%%0 Bool)
(declare-const %%location_label%%0 Bool)
(declare-const %%location_label%%1 Bool)
(declare-const %%location_label%%2 Bool)
(declare-const %%location_label%%3 Bool)
(declare-const %%location_label%%4 Bool)
(declare-const %%location_label%%5 Bool)
(declare-const %%location_label%%6 Bool)
(assert
 (not (=>
   (= decrease%init0 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!)))
   (or
    (and
     (=>
      (> (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!)) 0)
      (=>
       (= prefix@ (%Poly%vstd!seq.Seq<int.>. (vstd!seq.Seq.subrange.? $ INT (Poly%vstd!seq.Seq<int.>.
           s!
          ) (I 0) (I (Sub (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!)) 1))
       )))
       (and
        (=>
         %%location_label%%0
         (check_decrease_int (let
           ((s!$0 prefix@))
           (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!$0))
          ) decrease%init0 false
        ))
        (=>
         (ens%candidate!odd_indices_properties. prefix@)
         (=>
          (= oi_prefix@ (candidate!odd_indices.? (Poly%vstd!seq.Seq<int.>. prefix@)))
          (and
           (=>
            (has_type k@ INT)
            (=>
             (let
              ((tmp%%$ 0))
              (let
               ((tmp%%$1 (%I k@)))
               (let
                ((tmp%%$2 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. oi_prefix@))))
                (and
                 (<= tmp%%$ tmp%%$1)
                 (< tmp%%$1 tmp%%$2)
             ))))
             (=>
              (= tmp%1 (= (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. prefix@) (vstd!seq.Seq.index.?
                  $ INT (Poly%vstd!seq.Seq<int.>. oi_prefix@) k@
                 )
                ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.? $
                  INT (Poly%vstd!seq.Seq<int.>. oi_prefix@) k@
              ))))
              (and
               (=>
                %%location_label%%1
                tmp%1
               )
               (=>
                tmp%1
                (=>
                 %%location_label%%2
                 (not (= (EucMod (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
                       $ INT (Poly%vstd!seq.Seq<int.>. oi_prefix@) k@
                     ))
                    ) 2
                   ) 0
           ))))))))
           (=>
            (forall ((k$ Poly)) (!
              (=>
               (has_type k$ INT)
               (=>
                (let
                 ((tmp%%$ 0))
                 (let
                  ((tmp%%$4 (%I k$)))
                  (let
                   ((tmp%%$5 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. oi_prefix@))))
                   (and
                    (<= tmp%%$ tmp%%$4)
                    (< tmp%%$4 tmp%%$5)
                ))))
                (not (= (EucMod (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
                      $ INT (Poly%vstd!seq.Seq<int.>. oi_prefix@) k$
                    ))
                   ) 2
                  ) 0
              ))))
              :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
                 $ INT (Poly%vstd!seq.Seq<int.>. oi_prefix@) k$
              )))
              :qid user_candidate__odd_indices_properties_39
              :skolemid skolem_user_candidate__odd_indices_properties_39
            ))
            %%switch_label%%0
     )))))))
     (=>
      (not (> (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!)) 0))
      %%switch_label%%0
    ))
    (and
     (not %%switch_label%%0)
     (and
      (=>
       %%location_label%%3
       (= (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.? (Poly%vstd!seq.Seq<int.>.
            s!
         )))
        ) (candidate!count_odd.? (Poly%vstd!seq.Seq<int.>. s!))
      ))
      (and
       (=>
        %%location_label%%4
        (forall ((k$ Poly)) (!
          (=>
           (has_type k$ INT)
           (=>
            (let
             ((tmp%%$ 0))
             (let
              ((tmp%%$1 (%I k$)))
              (let
               ((tmp%%$2 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
                    (Poly%vstd!seq.Seq<int.>. s!)
               )))))
               (and
                (<= tmp%%$ tmp%%$1)
                (< tmp%%$1 tmp%%$2)
            ))))
            (let
             ((tmp%%$ 0))
             (let
              ((tmp%%$4 (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
                    (Poly%vstd!seq.Seq<int.>. s!)
                   )
                  ) k$
              ))))
              (let
               ((tmp%%$5 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. s!))))
               (and
                (<= tmp%%$ tmp%%$4)
                (< tmp%%$4 tmp%%$5)
          ))))))
          :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
              (Poly%vstd!seq.Seq<int.>. s!)
             )
            ) k$
          ))
          :qid user_candidate__odd_indices_properties_36
          :skolemid skolem_user_candidate__odd_indices_properties_36
       )))
       (and
        (=>
         %%location_label%%5
         (forall ((k$ Poly)) (!
           (=>
            (has_type k$ INT)
            (=>
             (let
              ((tmp%%$ 0))
              (let
               ((tmp%%$1 (%I k$)))
               (let
                ((tmp%%$2 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
                     (Poly%vstd!seq.Seq<int.>. s!)
                )))))
                (and
                 (<= tmp%%$ tmp%%$1)
                 (< tmp%%$1 tmp%%$2)
             ))))
             (not (= (EucMod (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
                   $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.? (Poly%vstd!seq.Seq<int.>. s!)))
                   k$
                 ))
                ) 2
               ) 0
           ))))
           :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s!) (vstd!seq.Seq.index.?
              $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.? (Poly%vstd!seq.Seq<int.>. s!)))
              k$
           )))
           :qid user_candidate__odd_indices_properties_37
           :skolemid skolem_user_candidate__odd_indices_properties_37
        )))
        (=>
         %%location_label%%6
         (forall ((i$ Poly) (j$ Poly)) (!
           (=>
            (and
             (has_type i$ INT)
             (has_type j$ INT)
            )
            (=>
             (let
              ((tmp%%$ 0))
              (let
               ((tmp%%$1 (%I i$)))
               (let
                ((tmp%%$2 (%I j$)))
                (let
                 ((tmp%%$3 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
                      (Poly%vstd!seq.Seq<int.>. s!)
                 )))))
                 (and
                  (and
                   (<= tmp%%$ tmp%%$1)
                   (< tmp%%$1 tmp%%$2)
                  )
                  (< tmp%%$2 tmp%%$3)
             )))))
             (< (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
                  (Poly%vstd!seq.Seq<int.>. s!)
                 )
                ) i$
               )
              ) (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
                  (Poly%vstd!seq.Seq<int.>. s!)
                 )
                ) j$
           )))))
           :pattern ((vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.?
               (Poly%vstd!seq.Seq<int.>. s!)
              )
             ) i$
            ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. (candidate!odd_indices.? (Poly%vstd!seq.Seq<int.>.
                s!
              ))
             ) j$
           ))
           :qid user_candidate__odd_indices_properties_38
           :skolemid skolem_user_candidate__odd_indices_properties_38
)))))))))))
(set-option :rlimit 30000000)
(set-option :rlimit 0)
(pop)
(declare-fun ens%candidate!zip_length. (vstd!seq.Seq<int.>. vstd!seq.Seq<int.>.) Bool)
(assert
 (forall ((xs! vstd!seq.Seq<int.>.) (ys! vstd!seq.Seq<int.>.)) (!
   (= (ens%candidate!zip_length. xs! ys!) (= (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2.
       $ INT $ INT
      ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (candidate!zip.? (Poly%vstd!seq.Seq<int.>.
         xs!
        ) (Poly%vstd!seq.Seq<int.>. ys!)
      ))
     ) (candidate!spec_min.? (I (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. xs!)))
      (I (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. ys!)))
   )))
   :pattern ((ens%candidate!zip_length. xs! ys!))
   :qid internal_ens__candidate!zip_length._definition
   :skolemid skolem_internal_ens__candidate!zip_length._definition
)))
(push)
(declare-const xs! vstd!seq.Seq<int.>.)
(declare-const ys! vstd!seq.Seq<int.>.)
(declare-const tmp%1 vstd!seq.Seq<int.>.)
(declare-const tmp%2 vstd!seq.Seq<int.>.)
(declare-const decrease%init0 Int)
(assert
 fuel_defaults
)
(declare-const %%switch_label%%0 Bool)
(declare-const %%location_label%%0 Bool)
(declare-const %%location_label%%1 Bool)
(assert
 (not (=>
   (= decrease%init0 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. xs!)))
   (or
    (and
     (=>
      (and
       (> (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. xs!)) 0)
       (> (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. ys!)) 0)
      )
      (=>
       (= tmp%1 (%Poly%vstd!seq.Seq<int.>. (vstd!seq.Seq.subrange.? $ INT (Poly%vstd!seq.Seq<int.>.
           xs!
          ) (I 1) (I (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. xs!)))
       )))
       (=>
        (= tmp%2 (%Poly%vstd!seq.Seq<int.>. (vstd!seq.Seq.subrange.? $ INT (Poly%vstd!seq.Seq<int.>.
            ys!
           ) (I 1) (I (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. ys!)))
        )))
        (and
         (=>
          %%location_label%%0
          (check_decrease_int (let
            ((xs!$0 tmp%1) (ys!$1 tmp%2))
            (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. xs!$0))
           ) decrease%init0 false
         ))
         (=>
          (ens%candidate!zip_length. tmp%1 tmp%2)
          %%switch_label%%0
     )))))
     (=>
      (not (and
        (> (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. xs!)) 0)
        (> (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. ys!)) 0)
      ))
      %%switch_label%%0
    ))
    (and
     (not %%switch_label%%0)
     (=>
      %%location_label%%1
      (= (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
         (candidate!zip.? (Poly%vstd!seq.Seq<int.>. xs!) (Poly%vstd!seq.Seq<int.>. ys!))
        )
       ) (candidate!spec_min.? (I (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. xs!)))
        (I (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. ys!)))
))))))))
(set-option :rlimit 30000000)
(set-option :rlimit 0)
(pop)
(declare-fun req%candidate!zip_element. (vstd!seq.Seq<int.>. vstd!seq.Seq<int.>. Int)
 Bool
)
(declare-const %%global_location_label%%5 Bool)
(assert
 (forall ((xs! vstd!seq.Seq<int.>.) (ys! vstd!seq.Seq<int.>.) (k! Int)) (!
   (= (req%candidate!zip_element. xs! ys! k!) (=>
     %%global_location_label%%5
     (let
      ((tmp%%$ 0))
      (let
       ((tmp%%$1 k!))
       (let
        ((tmp%%$2 (candidate!spec_min.? (I (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>.
              xs!
            ))
           ) (I (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. ys!)))
        )))
        (and
         (<= tmp%%$ tmp%%$1)
         (< tmp%%$1 tmp%%$2)
   ))))))
   :pattern ((req%candidate!zip_element. xs! ys! k!))
   :qid internal_req__candidate!zip_element._definition
   :skolemid skolem_internal_req__candidate!zip_element._definition
)))
(declare-fun ens%candidate!zip_element. (vstd!seq.Seq<int.>. vstd!seq.Seq<int.>. Int)
 Bool
)
(assert
 (forall ((xs! vstd!seq.Seq<int.>.) (ys! vstd!seq.Seq<int.>.) (k! Int)) (!
   (= (ens%candidate!zip_element. xs! ys! k!) (and
     (< k! (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
        (candidate!zip.? (Poly%vstd!seq.Seq<int.>. xs!) (Poly%vstd!seq.Seq<int.>. ys!))
     )))
     (= (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
         (candidate!zip.? (Poly%vstd!seq.Seq<int.>. xs!) (Poly%vstd!seq.Seq<int.>. ys!))
        ) (I k!)
       )
      ) (tuple%2./tuple%2 (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. xs!) (I k!))
       (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. ys!) (I k!))
   ))))
   :pattern ((ens%candidate!zip_element. xs! ys! k!))
   :qid internal_ens__candidate!zip_element._definition
   :skolemid skolem_internal_ens__candidate!zip_element._definition
)))
(push)
(declare-const xs! vstd!seq.Seq<int.>.)
(declare-const ys! vstd!seq.Seq<int.>.)
(declare-const k! Int)
(declare-const tmp%1 vstd!seq.Seq<int.>.)
(declare-const tmp%2 vstd!seq.Seq<int.>.)
(declare-const tmp%3 Int)
(declare-const decrease%init0 Int)
(assert
 fuel_defaults
)
(assert
 (let
  ((tmp%%$ 0))
  (let
   ((tmp%%$1 k!))
   (let
    ((tmp%%$2 (candidate!spec_min.? (I (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>.
          xs!
        ))
       ) (I (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. ys!)))
    )))
    (and
     (<= tmp%%$ tmp%%$1)
     (< tmp%%$1 tmp%%$2)
)))))
(declare-const %%switch_label%%0 Bool)
(declare-const %%location_label%%0 Bool)
(declare-const %%location_label%%1 Bool)
(declare-const %%location_label%%2 Bool)
(declare-const %%location_label%%3 Bool)
(assert
 (not (=>
   (= decrease%init0 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. xs!)))
   (=>
    (ens%candidate!zip_length. xs! ys!)
    (or
     (and
      (=>
       (> k! 0)
       (=>
        (= tmp%1 (%Poly%vstd!seq.Seq<int.>. (vstd!seq.Seq.subrange.? $ INT (Poly%vstd!seq.Seq<int.>.
            xs!
           ) (I 1) (I (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. xs!)))
        )))
        (=>
         (= tmp%2 (%Poly%vstd!seq.Seq<int.>. (vstd!seq.Seq.subrange.? $ INT (Poly%vstd!seq.Seq<int.>.
             ys!
            ) (I 1) (I (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. ys!)))
         )))
         (=>
          (= tmp%3 (Sub k! 1))
          (and
           (=>
            %%location_label%%0
            (check_decrease_int (let
              ((xs!$0 tmp%1) (ys!$1 tmp%2) (k!$2 tmp%3))
              (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. xs!$0))
             ) decrease%init0 false
           ))
           (and
            (=>
             %%location_label%%1
             (req%candidate!zip_element. tmp%1 tmp%2 tmp%3)
            )
            (=>
             (ens%candidate!zip_element. tmp%1 tmp%2 tmp%3)
             %%switch_label%%0
      )))))))
      (=>
       (not (> k! 0))
       %%switch_label%%0
     ))
     (and
      (not %%switch_label%%0)
      (and
       (=>
        %%location_label%%2
        (< k! (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
           (candidate!zip.? (Poly%vstd!seq.Seq<int.>. xs!) (Poly%vstd!seq.Seq<int.>. ys!))
       ))))
       (=>
        %%location_label%%3
        (ext_eq false (TYPE%tuple%2. $ INT $ INT) (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
           $ INT $ INT
          ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (candidate!zip.? (Poly%vstd!seq.Seq<int.>.
             xs!
            ) (Poly%vstd!seq.Seq<int.>. ys!)
           )
          ) (I k!)
         ) (Poly%tuple%2. (tuple%2./tuple%2 (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>.
             xs!
            ) (I k!)
           ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. ys!) (I k!))
)))))))))))
(set-option :rlimit 30000000)
(set-option :rlimit 0)
(pop)
(declare-fun ens%candidate!witness_matching_is_valid. (vstd!seq.Seq<int.>. vstd!seq.Seq<int.>.)
 Bool
)
(assert
 (forall ((a! vstd!seq.Seq<int.>.) (b! vstd!seq.Seq<int.>.)) (!
   (= (ens%candidate!witness_matching_is_valid. a! b!) (and
     (candidate!is_valid_matching.? (Poly%vstd!seq.Seq<int.>. a!) (Poly%vstd!seq.Seq<int.>.
       b!
      ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (candidate!witness_matching.? (Poly%vstd!seq.Seq<int.>.
         a!
        ) (Poly%vstd!seq.Seq<int.>. b!)
     )))
     (= (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
        (candidate!witness_matching.? (Poly%vstd!seq.Seq<int.>. a!) (Poly%vstd!seq.Seq<int.>.
          b!
       )))
      ) (candidate!matching_upper_bound.? (Poly%vstd!seq.Seq<int.>. a!) (Poly%vstd!seq.Seq<int.>.
        b!
   )))))
   :pattern ((ens%candidate!witness_matching_is_valid. a! b!))
   :qid internal_ens__candidate!witness_matching_is_valid._definition
   :skolemid skolem_internal_ens__candidate!witness_matching_is_valid._definition
)))
(push)
(declare-const a! vstd!seq.Seq<int.>.)
(declare-const b! vstd!seq.Seq<int.>.)
(declare-const tmp%1 Bool)
(declare-const k@ Poly)
(declare-const k$1@ Poly)
(declare-const k$2@ Poly)
(declare-const tmp%2 Bool)
(declare-const tmp%3 Bool)
(declare-const tmp%4 Bool)
(declare-const tmp%5 Bool)
(declare-const idx@ Int)
(declare-const i@ Poly)
(declare-const j@ Poly)
(declare-const tmp%6 Bool)
(declare-const tmp%7 Bool)
(declare-const ii@ Int)
(declare-const jj@ Int)
(declare-const tmp%8 Bool)
(declare-const i$1@ Poly)
(declare-const j$1@ Poly)
(declare-const tmp%9 Bool)
(declare-const tmp%10 Bool)
(declare-const ii$1@ Int)
(declare-const jj$1@ Int)
(declare-const tmp%11 Bool)
(declare-const ea@ vstd!seq.Seq<int.>.)
(declare-const ob@ vstd!seq.Seq<int.>.)
(declare-const oa@ vstd!seq.Seq<int.>.)
(declare-const eb@ vstd!seq.Seq<int.>.)
(declare-const p1@ vstd!seq.Seq<tuple%2<int./int.>.>.)
(declare-const p2@ vstd!seq.Seq<tuple%2<int./int.>.>.)
(declare-const m@ vstd!seq.Seq<tuple%2<int./int.>.>.)
(assert
 fuel_defaults
)
(declare-const %%switch_label%%0 Bool)
(declare-const %%switch_label%%1 Bool)
(declare-const %%switch_label%%2 Bool)
(declare-const %%switch_label%%3 Bool)
(declare-const %%switch_label%%4 Bool)
(declare-const %%location_label%%0 Bool)
(declare-const %%location_label%%1 Bool)
(declare-const %%location_label%%2 Bool)
(declare-const %%location_label%%3 Bool)
(declare-const %%location_label%%4 Bool)
(declare-const %%location_label%%5 Bool)
(declare-const %%location_label%%6 Bool)
(declare-const %%location_label%%7 Bool)
(declare-const %%location_label%%8 Bool)
(declare-const %%location_label%%9 Bool)
(declare-const %%location_label%%10 Bool)
(declare-const %%location_label%%11 Bool)
(declare-const %%location_label%%12 Bool)
(declare-const %%location_label%%13 Bool)
(declare-const %%location_label%%14 Bool)
(declare-const %%location_label%%15 Bool)
(declare-const %%location_label%%16 Bool)
(declare-const %%location_label%%17 Bool)
(declare-const %%location_label%%18 Bool)
(declare-const %%location_label%%19 Bool)
(assert
 (not (=>
   (= ea@ (candidate!even_indices.? (Poly%vstd!seq.Seq<int.>. a!)))
   (=>
    (= ob@ (candidate!odd_indices.? (Poly%vstd!seq.Seq<int.>. b!)))
    (=>
     (= oa@ (candidate!odd_indices.? (Poly%vstd!seq.Seq<int.>. a!)))
     (=>
      (= eb@ (candidate!even_indices.? (Poly%vstd!seq.Seq<int.>. b!)))
      (=>
       (ens%candidate!even_indices_properties. a!)
       (=>
        (ens%candidate!odd_indices_properties. b!)
        (=>
         (ens%candidate!odd_indices_properties. a!)
         (=>
          (ens%candidate!even_indices_properties. b!)
          (=>
           (ens%candidate!zip_length. ea@ ob@)
           (=>
            (ens%candidate!zip_length. oa@ eb@)
            (=>
             (= p1@ (candidate!zip.? (Poly%vstd!seq.Seq<int.>. ea@) (Poly%vstd!seq.Seq<int.>. ob@)))
             (=>
              (= p2@ (candidate!zip.? (Poly%vstd!seq.Seq<int.>. oa@) (Poly%vstd!seq.Seq<int.>. eb@)))
              (=>
               (= m@ (%Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (vstd!seq.Seq.add.? (DST $) (TYPE%tuple%2.
                   $ INT $ INT
                  ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. p1@) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                   p2@
               ))))
               (=>
                (= tmp%1 (ext_eq false (TYPE%vstd!seq.Seq. (DST $) (TYPE%tuple%2. $ INT $ INT)) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                   m@
                  ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (candidate!witness_matching.? (Poly%vstd!seq.Seq<int.>.
                     a!
                    ) (Poly%vstd!seq.Seq<int.>. b!)
                ))))
                (and
                 (=>
                  %%location_label%%0
                  tmp%1
                 )
                 (=>
                  tmp%1
                  (and
                   (=>
                    (has_type k@ INT)
                    (=>
                     (let
                      ((tmp%%$ 0))
                      (let
                       ((tmp%%$1 (%I k@)))
                       (let
                        ((tmp%%$2 (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                            p1@
                        ))))
                        (and
                         (<= tmp%%$ tmp%%$1)
                         (< tmp%%$1 tmp%%$2)
                     ))))
                     (and
                      (=>
                       %%location_label%%1
                       (req%candidate!zip_element. ea@ ob@ (%I k@))
                      )
                      (=>
                       (ens%candidate!zip_element. ea@ ob@ (%I k@))
                       (=>
                        %%location_label%%2
                        (ext_eq false (TYPE%tuple%2. $ INT $ INT) (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                           $ INT $ INT
                          ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. p1@) k@
                         ) (Poly%tuple%2. (tuple%2./tuple%2 (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>.
                             ea@
                            ) k@
                           ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. ob@) k@)
                   ))))))))
                   (=>
                    (forall ((k$ Poly)) (!
                      (=>
                       (has_type k$ INT)
                       (=>
                        (let
                         ((tmp%%$ 0))
                         (let
                          ((tmp%%$4 (%I k$)))
                          (let
                           ((tmp%%$5 (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                               p1@
                           ))))
                           (and
                            (<= tmp%%$ tmp%%$4)
                            (< tmp%%$4 tmp%%$5)
                        ))))
                        (= (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                            p1@
                           ) k$
                          )
                         ) (tuple%2./tuple%2 (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. ea@) k$)
                          (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. ob@) k$)
                      ))))
                      :pattern ((vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                         p1@
                        ) k$
                      ))
                      :qid user_candidate__witness_matching_is_valid_40
                      :skolemid skolem_user_candidate__witness_matching_is_valid_40
                    ))
                    (and
                     (=>
                      (has_type k$1@ INT)
                      (=>
                       (let
                        ((tmp%%$ 0))
                        (let
                         ((tmp%%$7 (%I k$1@)))
                         (let
                          ((tmp%%$8 (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                              p2@
                          ))))
                          (and
                           (<= tmp%%$ tmp%%$7)
                           (< tmp%%$7 tmp%%$8)
                       ))))
                       (and
                        (=>
                         %%location_label%%3
                         (req%candidate!zip_element. oa@ eb@ (%I k$1@))
                        )
                        (=>
                         (ens%candidate!zip_element. oa@ eb@ (%I k$1@))
                         (=>
                          %%location_label%%4
                          (ext_eq false (TYPE%tuple%2. $ INT $ INT) (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                             $ INT $ INT
                            ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. p2@) k$1@
                           ) (Poly%tuple%2. (tuple%2./tuple%2 (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>.
                               oa@
                              ) k$1@
                             ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. eb@) k$1@)
                     ))))))))
                     (=>
                      (forall ((k$ Poly)) (!
                        (=>
                         (has_type k$ INT)
                         (=>
                          (let
                           ((tmp%%$ 0))
                           (let
                            ((tmp%%$10 (%I k$)))
                            (let
                             ((tmp%%$11 (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                 p2@
                             ))))
                             (and
                              (<= tmp%%$ tmp%%$10)
                              (< tmp%%$10 tmp%%$11)
                          ))))
                          (= (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                              p2@
                             ) k$
                            )
                           ) (tuple%2./tuple%2 (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. oa@) k$)
                            (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. eb@) k$)
                        ))))
                        :pattern ((vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                           p2@
                          ) k$
                        ))
                        :qid user_candidate__witness_matching_is_valid_41
                        :skolemid skolem_user_candidate__witness_matching_is_valid_41
                      ))
                      (and
                       (=>
                        (has_type k$2@ INT)
                        (=>
                         (let
                          ((tmp%%$ 0))
                          (let
                           ((tmp%%$13 (%I k$2@)))
                           (let
                            ((tmp%%$14 (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                m@
                            ))))
                            (and
                             (<= tmp%%$ tmp%%$13)
                             (< tmp%%$13 tmp%%$14)
                         ))))
                         (or
                          (and
                           (=>
                            (< (%I k$2@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                               p1@
                            )))
                            (=>
                             (= tmp%2 (ext_eq false (TYPE%tuple%2. $ INT $ INT) (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                 $ INT $ INT
                                ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) k$2@
                               ) (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                 p1@
                                ) k$2@
                             )))
                             (and
                              (=>
                               %%location_label%%5
                               tmp%2
                              )
                              (=>
                               tmp%2
                               (=>
                                (= tmp%3 (ext_eq false (TYPE%tuple%2. $ INT $ INT) (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                    $ INT $ INT
                                   ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. p1@) k$2@
                                  ) (Poly%tuple%2. (tuple%2./tuple%2 (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>.
                                      ea@
                                     ) k$2@
                                    ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. ob@) k$2@)
                                ))))
                                (and
                                 (=>
                                  %%location_label%%6
                                  tmp%3
                                 )
                                 (=>
                                  tmp%3
                                  %%switch_label%%4
                           )))))))
                           (=>
                            (not (< (%I k$2@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                p1@
                            ))))
                            (=>
                             (= idx@ (Sub (%I k$2@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                 p1@
                             ))))
                             (=>
                              (= tmp%4 (ext_eq false (TYPE%tuple%2. $ INT $ INT) (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                  $ INT $ INT
                                 ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) k$2@
                                ) (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                  p2@
                                 ) (I idx@)
                              )))
                              (and
                               (=>
                                %%location_label%%7
                                tmp%4
                               )
                               (=>
                                tmp%4
                                (=>
                                 (= tmp%5 (ext_eq false (TYPE%tuple%2. $ INT $ INT) (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                     $ INT $ INT
                                    ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. p2@) (I idx@)
                                   ) (Poly%tuple%2. (tuple%2./tuple%2 (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>.
                                       oa@
                                      ) (I idx@)
                                     ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. eb@) (I idx@))
                                 ))))
                                 (and
                                  (=>
                                   %%location_label%%8
                                   tmp%5
                                  )
                                  (=>
                                   tmp%5
                                   %%switch_label%%4
                          )))))))))
                          (and
                           (not %%switch_label%%4)
                           (=>
                            %%location_label%%9
                            (and
                             (and
                              (let
                               ((tmp%%$ 0))
                               (let
                                ((tmp%%$16 (%I (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                       $ INT $ INT
                                      ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) k$2@
                                ))))))
                                (let
                                 ((tmp%%$17 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. a!))))
                                 (and
                                  (<= tmp%%$ tmp%%$16)
                                  (< tmp%%$16 tmp%%$17)
                              ))))
                              (let
                               ((tmp%%$ 0))
                               (let
                                ((tmp%%$19 (%I (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                       $ INT $ INT
                                      ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) k$2@
                                ))))))
                                (let
                                 ((tmp%%$20 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. b!))))
                                 (and
                                  (<= tmp%%$ tmp%%$19)
                                  (< tmp%%$19 tmp%%$20)
                             )))))
                             (= (EucMod (Add (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. a!) (tuple%2./tuple%2/0
                                   (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                      m@
                                     ) k$2@
                                 ))))
                                ) (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. b!) (tuple%2./tuple%2/1
                                   (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                      m@
                                     ) k$2@
                                )))))
                               ) 2
                              ) 1
                       )))))))
                       (=>
                        (forall ((k$ Poly)) (!
                          (=>
                           (has_type k$ INT)
                           (=>
                            (let
                             ((tmp%%$ 0))
                             (let
                              ((tmp%%$22 (%I k$)))
                              (let
                               ((tmp%%$23 (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                   m@
                               ))))
                               (and
                                (<= tmp%%$ tmp%%$22)
                                (< tmp%%$22 tmp%%$23)
                            ))))
                            (and
                             (and
                              (let
                               ((tmp%%$ 0))
                               (let
                                ((tmp%%$25 (%I (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                       $ INT $ INT
                                      ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) k$
                                ))))))
                                (let
                                 ((tmp%%$26 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. a!))))
                                 (and
                                  (<= tmp%%$ tmp%%$25)
                                  (< tmp%%$25 tmp%%$26)
                              ))))
                              (let
                               ((tmp%%$ 0))
                               (let
                                ((tmp%%$28 (%I (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                       $ INT $ INT
                                      ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) k$
                                ))))))
                                (let
                                 ((tmp%%$29 (vstd!seq.Seq.len.? $ INT (Poly%vstd!seq.Seq<int.>. b!))))
                                 (and
                                  (<= tmp%%$ tmp%%$28)
                                  (< tmp%%$28 tmp%%$29)
                             )))))
                             (= (EucMod (Add (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. a!) (tuple%2./tuple%2/0
                                   (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                      m@
                                     ) k$
                                 ))))
                                ) (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. b!) (tuple%2./tuple%2/1
                                   (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                      m@
                                     ) k$
                                )))))
                               ) 2
                              ) 1
                          ))))
                          :pattern ((tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                               $ INT $ INT
                              ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) k$
                          ))))
                          :qid user_candidate__witness_matching_is_valid_42
                          :skolemid skolem_user_candidate__witness_matching_is_valid_42
                        ))
                        (and
                         (=>
                          (has_type i@ INT)
                          (=>
                           (has_type j@ INT)
                           (=>
                            (let
                             ((tmp%%$ 0))
                             (let
                              ((tmp%%$31 (%I i@)))
                              (let
                               ((tmp%%$32 (%I j@)))
                               (let
                                ((tmp%%$33 (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                    m@
                                ))))
                                (and
                                 (and
                                  (<= tmp%%$ tmp%%$31)
                                  (< tmp%%$31 tmp%%$32)
                                 )
                                 (< tmp%%$32 tmp%%$33)
                            )))))
                            (or
                             (and
                              (=>
                               (and
                                (< (%I i@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                   p1@
                                )))
                                (< (%I j@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                   p1@
                               ))))
                               (=>
                                (= tmp%6 (and
                                  (= (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                       INT $ INT
                                      ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) i@
                                    ))
                                   ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. ea@) i@)
                                  )
                                  (= (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                       INT $ INT
                                      ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) j@
                                    ))
                                   ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. ea@) j@)
                                )))
                                (and
                                 (=>
                                  %%location_label%%10
                                  tmp%6
                                 )
                                 (=>
                                  tmp%6
                                  %%switch_label%%2
                              ))))
                              (=>
                               (not (and
                                 (< (%I i@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                    p1@
                                 )))
                                 (< (%I j@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                    p1@
                               )))))
                               (or
                                (and
                                 (=>
                                  (>= (%I i@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                     p1@
                                  )))
                                  (=>
                                   (= ii@ (Sub (%I i@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                       p1@
                                   ))))
                                   (=>
                                    (= jj@ (Sub (%I j@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                        p1@
                                    ))))
                                    (=>
                                     (= tmp%7 (and
                                       (= (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                            INT $ INT
                                           ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) i@
                                         ))
                                        ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. oa@) (I ii@))
                                       )
                                       (= (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                            INT $ INT
                                           ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) j@
                                         ))
                                        ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. oa@) (I jj@))
                                     )))
                                     (and
                                      (=>
                                       %%location_label%%11
                                       tmp%7
                                      )
                                      (=>
                                       tmp%7
                                       %%switch_label%%3
                                 ))))))
                                 (=>
                                  (not (>= (%I i@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                      p1@
                                  ))))
                                  (=>
                                   (= tmp%8 (and
                                     (= (EucMod (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. a!) (tuple%2./tuple%2/0
                                          (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                             m@
                                            ) i@
                                        ))))
                                       ) 2
                                      ) 0
                                     )
                                     (not (= (EucMod (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. a!) (tuple%2./tuple%2/0
                                           (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                              m@
                                             ) j@
                                         ))))
                                        ) 2
                                       ) 0
                                   ))))
                                   (and
                                    (=>
                                     %%location_label%%12
                                     tmp%8
                                    )
                                    (=>
                                     tmp%8
                                     %%switch_label%%3
                                )))))
                                (and
                                 (not %%switch_label%%3)
                                 %%switch_label%%2
                             ))))
                             (and
                              (not %%switch_label%%2)
                              (=>
                               %%location_label%%13
                               (not (= (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                     $ INT $ INT
                                    ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) i@
                                  ))
                                 ) (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                     INT $ INT
                                    ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) j@
                         )))))))))))
                         (=>
                          (forall ((i$ Poly) (j$ Poly)) (!
                            (=>
                             (and
                              (has_type i$ INT)
                              (has_type j$ INT)
                             )
                             (=>
                              (let
                               ((tmp%%$ 0))
                               (let
                                ((tmp%%$35 (%I i$)))
                                (let
                                 ((tmp%%$36 (%I j$)))
                                 (let
                                  ((tmp%%$37 (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                      m@
                                  ))))
                                  (and
                                   (and
                                    (<= tmp%%$ tmp%%$35)
                                    (< tmp%%$35 tmp%%$36)
                                   )
                                   (< tmp%%$36 tmp%%$37)
                              )))))
                              (not (= (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                    $ INT $ INT
                                   ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) i$
                                 ))
                                ) (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                    INT $ INT
                                   ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) j$
                            )))))))
                            :pattern ((tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                 $ INT $ INT
                                ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) i$
                              ))
                             ) (tuple%2./tuple%2/0 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                 INT $ INT
                                ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) j$
                            ))))
                            :qid user_candidate__witness_matching_is_valid_43
                            :skolemid skolem_user_candidate__witness_matching_is_valid_43
                          ))
                          (and
                           (=>
                            (has_type i$1@ INT)
                            (=>
                             (has_type j$1@ INT)
                             (=>
                              (let
                               ((tmp%%$ 0))
                               (let
                                ((tmp%%$39 (%I i$1@)))
                                (let
                                 ((tmp%%$40 (%I j$1@)))
                                 (let
                                  ((tmp%%$41 (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                      m@
                                  ))))
                                  (and
                                   (and
                                    (<= tmp%%$ tmp%%$39)
                                    (< tmp%%$39 tmp%%$40)
                                   )
                                   (< tmp%%$40 tmp%%$41)
                              )))))
                              (or
                               (and
                                (=>
                                 (and
                                  (< (%I i$1@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                     p1@
                                  )))
                                  (< (%I j$1@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                     p1@
                                 ))))
                                 (=>
                                  (= tmp%9 (and
                                    (= (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                         INT $ INT
                                        ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) i$1@
                                      ))
                                     ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. ob@) i$1@)
                                    )
                                    (= (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                         INT $ INT
                                        ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) j$1@
                                      ))
                                     ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. ob@) j$1@)
                                  )))
                                  (and
                                   (=>
                                    %%location_label%%14
                                    tmp%9
                                   )
                                   (=>
                                    tmp%9
                                    %%switch_label%%0
                                ))))
                                (=>
                                 (not (and
                                   (< (%I i$1@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                      p1@
                                   )))
                                   (< (%I j$1@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                      p1@
                                 )))))
                                 (or
                                  (and
                                   (=>
                                    (>= (%I i$1@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                       p1@
                                    )))
                                    (=>
                                     (= ii$1@ (Sub (%I i$1@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                         p1@
                                     ))))
                                     (=>
                                      (= jj$1@ (Sub (%I j$1@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                          p1@
                                      ))))
                                      (=>
                                       (= tmp%10 (and
                                         (= (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                              INT $ INT
                                             ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) i$1@
                                           ))
                                          ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. eb@) (I ii$1@))
                                         )
                                         (= (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                              INT $ INT
                                             ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) j$1@
                                           ))
                                          ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. eb@) (I jj$1@))
                                       )))
                                       (and
                                        (=>
                                         %%location_label%%15
                                         tmp%10
                                        )
                                        (=>
                                         tmp%10
                                         %%switch_label%%1
                                   ))))))
                                   (=>
                                    (not (>= (%I i$1@) (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                        p1@
                                    ))))
                                    (=>
                                     (= tmp%11 (and
                                       (not (= (EucMod (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. b!) (tuple%2./tuple%2/1
                                             (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                                m@
                                               ) i$1@
                                           ))))
                                          ) 2
                                         ) 0
                                       ))
                                       (= (EucMod (%I (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. b!) (tuple%2./tuple%2/1
                                            (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                               m@
                                              ) j$1@
                                          ))))
                                         ) 2
                                        ) 0
                                     )))
                                     (and
                                      (=>
                                       %%location_label%%16
                                       tmp%11
                                      )
                                      (=>
                                       tmp%11
                                       %%switch_label%%1
                                  )))))
                                  (and
                                   (not %%switch_label%%1)
                                   %%switch_label%%0
                               ))))
                               (and
                                (not %%switch_label%%0)
                                (=>
                                 %%location_label%%17
                                 (not (= (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                       $ INT $ INT
                                      ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) i$1@
                                    ))
                                   ) (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                       INT $ INT
                                      ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) j$1@
                           )))))))))))
                           (=>
                            (forall ((i$ Poly) (j$ Poly)) (!
                              (=>
                               (and
                                (has_type i$ INT)
                                (has_type j$ INT)
                               )
                               (=>
                                (let
                                 ((tmp%%$ 0))
                                 (let
                                  ((tmp%%$43 (%I i$)))
                                  (let
                                   ((tmp%%$44 (%I j$)))
                                   (let
                                    ((tmp%%$45 (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                        m@
                                    ))))
                                    (and
                                     (and
                                      (<= tmp%%$ tmp%%$43)
                                      (< tmp%%$43 tmp%%$44)
                                     )
                                     (< tmp%%$44 tmp%%$45)
                                )))))
                                (not (= (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                      $ INT $ INT
                                     ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) i$
                                   ))
                                  ) (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                      INT $ INT
                                     ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) j$
                              )))))))
                              :pattern ((tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2.
                                   $ INT $ INT
                                  ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) i$
                                ))
                               ) (tuple%2./tuple%2/1 (%Poly%tuple%2. (vstd!seq.Seq.index.? (DST $) (TYPE%tuple%2. $
                                   INT $ INT
                                  ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. m@) j$
                              ))))
                              :qid user_candidate__witness_matching_is_valid_44
                              :skolemid skolem_user_candidate__witness_matching_is_valid_44
                            ))
                            (and
                             (=>
                              %%location_label%%18
                              (candidate!is_valid_matching.? (Poly%vstd!seq.Seq<int.>. a!) (Poly%vstd!seq.Seq<int.>.
                                b!
                               ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (candidate!witness_matching.? (Poly%vstd!seq.Seq<int.>.
                                  a!
                                 ) (Poly%vstd!seq.Seq<int.>. b!)
                             ))))
                             (=>
                              %%location_label%%19
                              (= (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
                                 (candidate!witness_matching.? (Poly%vstd!seq.Seq<int.>. a!) (Poly%vstd!seq.Seq<int.>.
                                   b!
                                )))
                               ) (candidate!matching_upper_bound.? (Poly%vstd!seq.Seq<int.>. a!) (Poly%vstd!seq.Seq<int.>.
                                 b!
)))))))))))))))))))))))))))))))))
(set-option :rlimit 30000000)
(set-option :rlimit 0)
(pop)
(declare-fun req%candidate!neko_finds_grapes. (alloc!vec.Vec<i64./alloc!alloc.Global.>.
  alloc!vec.Vec<i64./alloc!alloc.Global.>.
 ) Bool
)
(declare-const %%global_location_label%%6 Bool)
(declare-const %%global_location_label%%7 Bool)
(declare-const %%global_location_label%%8 Bool)
(assert
 (forall ((a! alloc!vec.Vec<i64./alloc!alloc.Global.>.) (b! alloc!vec.Vec<i64./alloc!alloc.Global.>.))
  (!
   (= (req%candidate!neko_finds_grapes. a! b!) (and
     (=>
      %%global_location_label%%6
      (<= (vstd!seq.Seq.len.? $ (SINT 64) (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. $ (
           SINT 64
          ) $ TYPE%alloc!alloc.Global.
         ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
        )
       ) 9223372036854775807
     ))
     (=>
      %%global_location_label%%7
      (<= (vstd!seq.Seq.len.? $ (SINT 64) (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. $ (
           SINT 64
          ) $ TYPE%alloc!alloc.Global.
         ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. b!)
        )
       ) 9223372036854775807
     ))
     (=>
      %%global_location_label%%8
      (<= (nClip (Add (vstd!seq.Seq.len.? $ (SINT 64) (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec.
            $ (SINT 64) $ TYPE%alloc!alloc.Global.
           ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
          )
         ) (vstd!seq.Seq.len.? $ (SINT 64) (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. $ (SINT
             64
            ) $ TYPE%alloc!alloc.Global.
           ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. b!)
        )))
       ) 9223372036854775807
   ))))
   :pattern ((req%candidate!neko_finds_grapes. a! b!))
   :qid internal_req__candidate!neko_finds_grapes._definition
   :skolemid skolem_internal_req__candidate!neko_finds_grapes._definition
)))
(declare-fun ens%candidate!neko_finds_grapes. (alloc!vec.Vec<i64./alloc!alloc.Global.>.
  alloc!vec.Vec<i64./alloc!alloc.Global.>. Int
 ) Bool
)
(declare-fun %%lambda%%1 () %%Function%%)
(assert
 (forall ((_i$ Poly) (x$ Poly)) (!
   (= (%%apply%%1 %%lambda%%1 _i$ x$) x$)
   :pattern ((%%apply%%1 %%lambda%%1 _i$ x$))
)))
(assert
 (forall ((a! alloc!vec.Vec<i64./alloc!alloc.Global.>.) (b! alloc!vec.Vec<i64./alloc!alloc.Global.>.)
   (max_chests! Int)
  ) (!
   (= (ens%candidate!neko_finds_grapes. a! b! max_chests!) (and
     (iInv 64 max_chests!)
     (candidate!is_valid_matching.? (vstd!seq_lib.impl&%0.map.? $ (SINT 64) $ INT (vstd!view.View.view.?
        $ (TYPE%alloc!vec.Vec. $ (SINT 64) $ TYPE%alloc!alloc.Global.) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>.
         a!
        )
       ) (Poly%fun%2. (mk_fun %%lambda%%1))
      ) (vstd!seq_lib.impl&%0.map.? $ (SINT 64) $ INT (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec.
         $ (SINT 64) $ TYPE%alloc!alloc.Global.
        ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. b!)
       ) (Poly%fun%2. (mk_fun %%lambda%%1))
      ) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>. (candidate!witness_matching.? (vstd!seq_lib.impl&%0.map.?
         $ (SINT 64) $ INT (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. $ (SINT 64) $ TYPE%alloc!alloc.Global.)
          (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
         ) (Poly%fun%2. (mk_fun %%lambda%%1))
        ) (vstd!seq_lib.impl&%0.map.? $ (SINT 64) $ INT (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec.
           $ (SINT 64) $ TYPE%alloc!alloc.Global.
          ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. b!)
         ) (Poly%fun%2. (mk_fun %%lambda%%1))
     ))))
     (= (vstd!seq.Seq.len.? (DST $) (TYPE%tuple%2. $ INT $ INT) (Poly%vstd!seq.Seq<tuple%2<int./int.>.>.
        (candidate!witness_matching.? (vstd!seq_lib.impl&%0.map.? $ (SINT 64) $ INT (vstd!view.View.view.?
           $ (TYPE%alloc!vec.Vec. $ (SINT 64) $ TYPE%alloc!alloc.Global.) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>.
            a!
           )
          ) (Poly%fun%2. (mk_fun %%lambda%%1))
         ) (vstd!seq_lib.impl&%0.map.? $ (SINT 64) $ INT (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec.
            $ (SINT 64) $ TYPE%alloc!alloc.Global.
           ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. b!)
          ) (Poly%fun%2. (mk_fun %%lambda%%1))
       )))
      ) max_chests!
     )
     (= max_chests! (candidate!matching_upper_bound.? (vstd!seq_lib.impl&%0.map.? $ (SINT
         64
        ) $ INT (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. $ (SINT 64) $ TYPE%alloc!alloc.Global.)
         (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
        ) (Poly%fun%2. (mk_fun %%lambda%%1))
       ) (vstd!seq_lib.impl&%0.map.? $ (SINT 64) $ INT (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec.
          $ (SINT 64) $ TYPE%alloc!alloc.Global.
         ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. b!)
        ) (Poly%fun%2. (mk_fun %%lambda%%1))
   )))))
   :pattern ((ens%candidate!neko_finds_grapes. a! b! max_chests!))
   :qid internal_ens__candidate!neko_finds_grapes._definition
   :skolemid skolem_internal_ens__candidate!neko_finds_grapes._definition
)))
(push)
(declare-const max_chests! Int)
(declare-const a! alloc!vec.Vec<i64./alloc!alloc.Global.>.)
(declare-const b! alloc!vec.Vec<i64./alloc!alloc.Global.>.)
(declare-const verus_tmp_a_spec@ vstd!seq.Seq<int.>.)
(declare-const verus_tmp_b_spec@ vstd!seq.Seq<int.>.)
(declare-const tmp%1 Int)
(declare-const tmp%2 Int)
(declare-const tmp%3 Bool)
(declare-const tmp%4 Bool)
(declare-const s_new@ vstd!seq.Seq<int.>.)
(declare-const tmp%5 Poly)
(declare-const tmp%6 Poly)
(declare-const decrease%init0%0 Int)
(declare-const tmp%7 Bool)
(declare-const tmp%8 Int)
(declare-const tmp%9 Int)
(declare-const tmp%10 Bool)
(declare-const tmp%11 Bool)
(declare-const tmp%12 Bool)
(declare-const s_new$1@ vstd!seq.Seq<int.>.)
(declare-const tmp%13 Poly)
(declare-const tmp%14 Poly)
(declare-const decrease%init1%0 Int)
(declare-const tmp%15 Bool)
(declare-const verus_tmp@0 vstd!seq.Seq<int.>.)
(declare-const a_spec@0 vstd!seq.Seq<int.>.)
(declare-const verus_tmp$1@0 vstd!seq.Seq<int.>.)
(declare-const b_spec@0 vstd!seq.Seq<int.>.)
(declare-const a0@0 Int)
(declare-const a1@0 Int)
(declare-const b0@0 Int)
(declare-const b1@0 Int)
(declare-const i@0 Int)
(declare-const x@ Int)
(declare-const y@ Int)
(declare-const max_chests@ Int)
(assert
 fuel_defaults
)
(assert
 (iInv 64 a0@0)
)
(assert
 (iInv 64 a1@0)
)
(assert
 (iInv 64 b0@0)
)
(assert
 (iInv 64 b1@0)
)
(assert
 (uInv SZ i@0)
)
(assert
 (uInv SZ tmp%1)
)
(assert
 (uInv SZ tmp%2)
)
(declare-const a0@1 Int)
(declare-const a1@1 Int)
(declare-const i@1 Int)
(declare-const %%switch_label%%0 Bool)
(declare-const %%location_label%%0 Bool)
(declare-const %%location_label%%1 Bool)
(declare-const %%location_label%%2 Bool)
(declare-const %%location_label%%3 Bool)
(declare-const %%location_label%%4 Bool)
(declare-const %%location_label%%5 Bool)
(declare-const %%location_label%%6 Bool)
(declare-const %%location_label%%7 Bool)
(declare-const %%location_label%%8 Bool)
(declare-const %%location_label%%9 Bool)
(declare-const %%location_label%%10 Bool)
(declare-const %%location_label%%11 Bool)
(declare-const %%location_label%%12 Bool)
(declare-const %%location_label%%13 Bool)
(declare-const %%location_label%%14 Bool)
(declare-const %%location_label%%15 Bool)
(declare-const %%location_label%%16 Bool)
(declare-const %%location_label%%17 Bool)
(assert
 (not (=>
   (let
    ((tmp%%$ 0))
    (let
     ((tmp%%$1 i@0))
     (let
      ((tmp%%$2 (vstd!std_specs.vec.spec_vec_len.? $ (SINT 64) $ TYPE%alloc!alloc.Global.
         (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
      )))
      (and
       (<= tmp%%$ tmp%%$1)
       (<= tmp%%$1 tmp%%$2)
   ))))
   (=>
    (<= (vstd!seq.Seq.len.? $ (SINT 64) (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. $ (
         SINT 64
        ) $ TYPE%alloc!alloc.Global.
       ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
      )
     ) 9223372036854775807
    )
    (=>
     (<= (vstd!seq.Seq.len.? $ (SINT 64) (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. $ (
          SINT 64
         ) $ TYPE%alloc!alloc.Global.
        ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. b!)
       )
      ) 9223372036854775807
     )
     (=>
      (<= (nClip (Add (vstd!seq.Seq.len.? $ (SINT 64) (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec.
            $ (SINT 64) $ TYPE%alloc!alloc.Global.
           ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
          )
         ) (vstd!seq.Seq.len.? $ (SINT 64) (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. $ (SINT
             64
            ) $ TYPE%alloc!alloc.Global.
           ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. b!)
        )))
       ) 9223372036854775807
      )
      (=>
       (= a0@0 (candidate!count_even.? (vstd!seq.Seq.subrange.? $ INT (Poly%vstd!seq.Seq<int.>.
           a_spec@0
          ) (I 0) (I i@0)
       )))
       (=>
        (= a1@0 (candidate!count_odd.? (vstd!seq.Seq.subrange.? $ INT (Poly%vstd!seq.Seq<int.>.
            a_spec@0
           ) (I 0) (I i@0)
        )))
        (=>
         (>= a0@0 0)
         (=>
          (>= a1@0 0)
          (=>
           (= (Add a0@0 a1@0) i@0)
           (=>
            (ext_eq false (TYPE%vstd!seq.Seq. $ INT) (Poly%vstd!seq.Seq<int.>. a_spec@0) (vstd!seq_lib.impl&%0.map.?
              $ (SINT 64) $ INT (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. $ (SINT 64) $ TYPE%alloc!alloc.Global.)
               (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
              ) (Poly%fun%2. (mk_fun %%lambda%%1))
            ))
            (=>
             (= decrease%init0%0 (Sub (vstd!std_specs.vec.spec_vec_len.? $ (SINT 64) $ TYPE%alloc!alloc.Global.
                (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
               ) i@0
             ))
             (=>
              (= tmp%2 i@0)
              (=>
               (ens%alloc!vec.impl&%1.len. $ (SINT 64) $ TYPE%alloc!alloc.Global. (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>.
                 a!
                ) tmp%1
               )
               (=>
                (< tmp%2 tmp%1)
                (=>
                 (= s_new@ (%Poly%vstd!seq.Seq<int.>. (vstd!seq.Seq.subrange.? $ INT (Poly%vstd!seq.Seq<int.>.
                     a_spec@0
                    ) (I 0) (I (Add i@0 1))
                 )))
                 (=>
                  (= tmp%3 (ext_eq false (TYPE%vstd!seq.Seq. $ INT) (Poly%vstd!seq.Seq<int.>. s_new@)
                    (vstd!seq.Seq.push.? $ INT (vstd!seq.Seq.subrange.? $ INT (Poly%vstd!seq.Seq<int.>.
                       a_spec@0
                      ) (I 0) (I i@0)
                     ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. a_spec@0) (I i@0))
                  )))
                  (and
                   (=>
                    %%location_label%%0
                    tmp%3
                   )
                   (=>
                    tmp%3
                    (=>
                     (= tmp%4 (= (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. s_new@) (I (Sub (vstd!seq.Seq.len.?
                           $ INT (Poly%vstd!seq.Seq<int.>. s_new@)
                          ) 1
                        ))
                       ) (vstd!seq.Seq.index.? $ INT (Poly%vstd!seq.Seq<int.>. a_spec@0) (I i@0))
                     ))
                     (and
                      (=>
                       %%location_label%%1
                       tmp%4
                      )
                      (=>
                       tmp%4
                       (and
                        (=>
                         %%location_label%%2
                         (req%vstd!std_specs.vec.vec_index. $ (SINT 64) $ TYPE%alloc!alloc.Global. (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>.
                           a!
                          ) i@0
                        ))
                        (=>
                         (ens%vstd!std_specs.vec.vec_index. $ (SINT 64) $ TYPE%alloc!alloc.Global. (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>.
                           a!
                          ) i@0 tmp%5
                         )
                         (and
                          (=>
                           %%location_label%%3
                           (req%core!ops.arith.Rem.rem. $ (SINT 64) $ (SINT 64) tmp%5 (I 2))
                          )
                          (=>
                           (ens%core!ops.arith.Rem.rem. $ (SINT 64) $ (SINT 64) tmp%5 (I 2) tmp%6)
                           (or
                            (and
                             (=>
                              (= (%I tmp%6) 0)
                              (and
                               (=>
                                %%location_label%%4
                                (iInv 64 (Add a0@0 1))
                               )
                               (=>
                                (iInv 64 (Add a0@0 1))
                                (=>
                                 (= a0@1 (iClip 64 (Add a0@0 1)))
                                 (=>
                                  (= a1@1 a1@0)
                                  %%switch_label%%0
                             )))))
                             (=>
                              (not (= (%I tmp%6) 0))
                              (and
                               (=>
                                %%location_label%%5
                                (iInv 64 (Add a1@0 1))
                               )
                               (=>
                                (iInv 64 (Add a1@0 1))
                                (=>
                                 (= a1@1 (iClip 64 (Add a1@0 1)))
                                 (=>
                                  (= a0@1 a0@0)
                                  %%switch_label%%0
                            ))))))
                            (and
                             (not %%switch_label%%0)
                             (and
                              (=>
                               %%location_label%%6
                               (uInv SZ (Add i@0 1))
                              )
                              (=>
                               (uInv SZ (Add i@0 1))
                               (=>
                                (= i@1 (uClip SZ (Add i@0 1)))
                                (and
                                 (=>
                                  %%location_label%%7
                                  (let
                                   ((tmp%%$ 0))
                                   (let
                                    ((tmp%%$1 i@1))
                                    (let
                                     ((tmp%%$2 (vstd!std_specs.vec.spec_vec_len.? $ (SINT 64) $ TYPE%alloc!alloc.Global.
                                        (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
                                     )))
                                     (and
                                      (<= tmp%%$ tmp%%$1)
                                      (<= tmp%%$1 tmp%%$2)
                                 )))))
                                 (and
                                  (=>
                                   %%location_label%%8
                                   (<= (vstd!seq.Seq.len.? $ (SINT 64) (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. $ (
                                        SINT 64
                                       ) $ TYPE%alloc!alloc.Global.
                                      ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
                                     )
                                    ) 9223372036854775807
                                  ))
                                  (and
                                   (=>
                                    %%location_label%%9
                                    (<= (vstd!seq.Seq.len.? $ (SINT 64) (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. $ (
                                         SINT 64
                                        ) $ TYPE%alloc!alloc.Global.
                                       ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. b!)
                                      )
                                     ) 9223372036854775807
                                   ))
                                   (and
                                    (=>
                                     %%location_label%%10
                                     (<= (nClip (Add (vstd!seq.Seq.len.? $ (SINT 64) (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec.
                                           $ (SINT 64) $ TYPE%alloc!alloc.Global.
                                          ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
                                         )
                                        ) (vstd!seq.Seq.len.? $ (SINT 64) (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. $ (SINT
                                            64
                                           ) $ TYPE%alloc!alloc.Global.
                                          ) (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. b!)
                                       )))
                                      ) 9223372036854775807
                                    ))
                                    (and
                                     (=>
                                      %%location_label%%11
                                      (= a0@1 (candidate!count_even.? (vstd!seq.Seq.subrange.? $ INT (Poly%vstd!seq.Seq<int.>.
                                          a_spec@0
                                         ) (I 0) (I i@1)
                                     ))))
                                     (and
                                      (=>
                                       %%location_label%%12
                                       (= a1@1 (candidate!count_odd.? (vstd!seq.Seq.subrange.? $ INT (Poly%vstd!seq.Seq<int.>.
                                           a_spec@0
                                          ) (I 0) (I i@1)
                                      ))))
                                      (and
                                       (=>
                                        %%location_label%%13
                                        (>= a0@1 0)
                                       )
                                       (and
                                        (=>
                                         %%location_label%%14
                                         (>= a1@1 0)
                                        )
                                        (and
                                         (=>
                                          %%location_label%%15
                                          (= (Add a0@1 a1@1) i@1)
                                         )
                                         (and
                                          (=>
                                           %%location_label%%16
                                           (ext_eq false (TYPE%vstd!seq.Seq. $ INT) (Poly%vstd!seq.Seq<int.>. a_spec@0) (vstd!seq_lib.impl&%0.map.?
                                             $ (SINT 64) $ INT (vstd!view.View.view.? $ (TYPE%alloc!vec.Vec. $ (SINT 64) $ TYPE%alloc!alloc.Global.)
                                              (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
                                             ) (Poly%fun%2. (mk_fun %%lambda%%1))
                                          )))
                                          (=>
                                           %%location_label%%17
                                           (check_decrease_int (Sub (vstd!std_specs.vec.spec_vec_len.? $ (SINT 64) $ TYPE%alloc!alloc.Global.
                                              (Poly%alloc!vec.Vec<i64./alloc!alloc.Global.>. a!)
                                             ) i@1
                                            ) decrease%init0%0 false
))))))))))))))))))))))))))))))))))))))))))))
(set-option :rlimit 30000000)
(check-sat)
