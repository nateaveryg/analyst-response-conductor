package vector

import (
	"math"
	"testing"
)

func TestComputeSemanticUnitVector(t *testing.T) {
	t.Run("produces deterministic 768-d L2-normalized vector", func(t *testing.T) {
		v1 := ComputeSemanticUnitVector("Google Cloud Run serverless container concurrency and multi-region traffic splitting", Dimensions)
		v2 := ComputeSemanticUnitVector("Google Cloud Run serverless container concurrency and multi-region traffic splitting", 0)

		if len(v1) != Dimensions || len(v2) != Dimensions {
			t.Fatalf("expected length %d, got %d and %d", Dimensions, len(v1), len(v2))
		}
		if err := ValidateVector(v1); err != nil {
			t.Fatalf("expected valid unit vector, got error: %v", err)
		}
		if IsZeroVector(v1) {
			t.Fatalf("non-empty domain text should not produce a zero vector")
		}

		var normSq float64
		for i := range v1 {
			if v1[i] != v2[i] {
				t.Fatalf("vector mismatch at index %d: %v vs %v", i, v1[i], v2[i])
			}
			normSq += float64(v1[i]) * float64(v1[i])
		}
		norm := math.Sqrt(normSq)
		if math.Abs(norm-1.0) > 1e-5 {
			t.Errorf("expected L2 norm ~1.0, got %f", norm)
		}
	})

	t.Run("returns 768-d zero vector for blank or punctuation-only input", func(t *testing.T) {
		for _, input := range []string{"", "   \t\n ", "!!! ??? --- ..."} {
			v := ComputeSemanticUnitVector(input, Dimensions)
			if len(v) != Dimensions {
				t.Errorf("input %q: expected length %d, got %d", input, Dimensions, len(v))
			}
			if !IsZeroVector(v) {
				t.Errorf("input %q: expected zero vector", input)
			}
			if err := ValidateVector(v); err == nil {
				t.Errorf("input %q: ValidateVector should reject zero vector", input)
			}
		}
	})

	t.Run("groups semantically related domains closer than unrelated domains", func(t *testing.T) {
		cloudRun := ComputeSemanticUnitVector("Cloud Run serverless autoscaling cold start concurrency", Dimensions)
		serverlessQuery := ComputeSemanticUnitVector("Describe serverless container concurrency and scale to zero", Dimensions)
		sovereignQuery := ComputeSemanticUnitVector("Sovereign EU data residency CMEK encryption boundary", Dimensions)

		sameDomain := CosineSimilarity(cloudRun, serverlessQuery)
		crossDomain := CosineSimilarity(cloudRun, sovereignQuery)
		if sameDomain <= crossDomain {
			t.Errorf("expected same-domain similarity (%f) > cross-domain similarity (%f)", sameDomain, crossDomain)
		}
	})
}

func TestValidateVectorAndIsZeroVector(t *testing.T) {
	unitVec := ComputeSemanticUnitVector("SLSA Level 3 provenance and Binary Authorization", Dimensions)
	zeroVec := make([]float32, Dimensions)

	nanVec := append([]float32(nil), unitVec...)
	nanVec[42] = float32(math.NaN())

	posInfVec := append([]float32(nil), unitVec...)
	posInfVec[100] = float32(math.Inf(1))

	negInfVec := append([]float32(nil), unitVec...)
	negInfVec[767] = float32(math.Inf(-1))

	tests := []struct {
		name             string
		vec              []float32
		wantFiniteErr    bool
		wantValidateErr  bool
		wantIsZeroVector bool
	}{
		{name: "valid 768-d unit vector", vec: unitVec, wantFiniteErr: false, wantValidateErr: false, wantIsZeroVector: false},
		{name: "all-zero 768-d vector", vec: zeroVec, wantFiniteErr: false, wantValidateErr: true, wantIsZeroVector: true},
		{name: "nil slice", vec: nil, wantFiniteErr: true, wantValidateErr: true, wantIsZeroVector: false},
		{name: "short vector 767-d", vec: make([]float32, Dimensions-1), wantFiniteErr: true, wantValidateErr: true, wantIsZeroVector: false},
		{name: "oversized vector 769-d", vec: make([]float32, Dimensions+1), wantFiniteErr: true, wantValidateErr: true, wantIsZeroVector: false},
		{name: "contains NaN", vec: nanVec, wantFiniteErr: true, wantValidateErr: true, wantIsZeroVector: false},
		{name: "contains +Inf", vec: posInfVec, wantFiniteErr: true, wantValidateErr: true, wantIsZeroVector: false},
		{name: "contains -Inf", vec: negInfVec, wantFiniteErr: true, wantValidateErr: true, wantIsZeroVector: false},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			if err := ValidateFiniteDimensions(tc.vec); (err != nil) != tc.wantFiniteErr {
				t.Errorf("ValidateFiniteDimensions() err=%v, wantErr=%v", err, tc.wantFiniteErr)
			}
			if err := ValidateVector(tc.vec); (err != nil) != tc.wantValidateErr {
				t.Errorf("ValidateVector() err=%v, wantErr=%v", err, tc.wantValidateErr)
			}
			if got := IsZeroVector(tc.vec); got != tc.wantIsZeroVector {
				t.Errorf("IsZeroVector() = %v, want %v", got, tc.wantIsZeroVector)
			}
		})
	}
}

func TestCosineSimilarityAndClamp(t *testing.T) {
	t.Run("cosine similarity edge cases", func(t *testing.T) {
		tests := []struct {
			name string
			a, b []float32
			want float64
		}{
			{name: "identical", a: []float32{1, 0, 0}, b: []float32{1, 0, 0}, want: 1.0},
			{name: "orthogonal", a: []float32{1, 0}, b: []float32{0, 1}, want: 0.0},
			{name: "opposite", a: []float32{1, 0}, b: []float32{-1, 0}, want: -1.0},
			{name: "mismatched lengths", a: []float32{1, 0}, b: []float32{1}, want: 0.0},
			{name: "empty vectors", a: []float32{}, b: []float32{}, want: 0.0},
			{name: "zero vector", a: []float32{0, 0}, b: []float32{1, 2}, want: 0.0},
			{name: "NaN element", a: []float32{float32(math.NaN()), 1}, b: []float32{1, 1}, want: 0.0},
			{name: "Inf element", a: []float32{1, 1}, b: []float32{float32(math.Inf(1)), 1}, want: 0.0},
		}
		for _, tc := range tests {
			got := CosineSimilarity(tc.a, tc.b)
			if math.Abs(got-tc.want) > 1e-6 {
				t.Errorf("%s: CosineSimilarity = %f, want %f", tc.name, got, tc.want)
			}
		}
	})

	t.Run("ClampCosineSimilarity sanitizes bounds and non-finite inputs", func(t *testing.T) {
		tests := []struct {
			in   float64
			want float64
		}{
			{in: math.NaN(), want: 0.0},
			{in: math.Inf(1), want: 0.0},
			{in: math.Inf(-1), want: 0.0},
			{in: -0.5, want: 0.0},
			{in: 0.0, want: 0.0},
			{in: 0.732, want: 0.732},
			{in: 1.0, want: 1.0},
			{in: 1.42, want: 1.0},
		}
		for _, tc := range tests {
			got := ClampCosineSimilarity(tc.in)
			if got != tc.want {
				t.Errorf("ClampCosineSimilarity(%v) = %v, want %v", tc.in, got, tc.want)
			}
		}
	})
}
