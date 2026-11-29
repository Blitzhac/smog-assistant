import React, { useMemo, useState } from "react";
import {
  Keyboard,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { CITIES, CityOption } from "../context/HouseholdContext";

interface CitySearchPickerProps {
  selectedCity: CityOption;
  onSelectCity: (city: CityOption) => void;
  placeholder?: string;
}

export function CitySearchPicker({
  selectedCity,
  onSelectCity,
  placeholder = "Search city (e.g. Kochi, Mumbai, Chennai)...",
}: CitySearchPickerProps) {
  const [query, setQuery] = useState(selectedCity.label);
  const [isOpen, setIsOpen] = useState(false);

  const normalizedQuery = query.trim().toLowerCase();

  const suggestions = useMemo(() => {
    if (!normalizedQuery) return CITIES;
    return CITIES.filter(
      (c) =>
        c.label.toLowerCase().includes(normalizedQuery) ||
        c.region_code.toLowerCase().includes(normalizedQuery)
    );
  }, [normalizedQuery]);

  function handleSelect(city: CityOption) {
    onSelectCity(city);
    setQuery(city.label);
    setIsOpen(false);
    Keyboard.dismiss();
  }

  function handleClear() {
    setQuery("");
    setIsOpen(true);
  }

  return (
    <View style={styles.wrapper}>
      <View style={styles.inputWrap}>
        <TextInput
          style={styles.input}
          value={query}
          onChangeText={(text) => {
            setQuery(text);
            setIsOpen(true);
          }}
          onFocus={() => setIsOpen(true)}
          placeholder={placeholder}
          placeholderTextColor="#94a3b8"
          autoCorrect={false}
          autoCapitalize="words"
          returnKeyType="search"
        />
        {query.length > 0 && (
          <Pressable
            onPress={handleClear}
            style={styles.clearBtn}
            hitSlop={8}
          >
            <Text style={styles.clearBtnText}>✕</Text>
          </Pressable>
        )}
      </View>

      {isOpen && (
        <View style={styles.dropdown}>
          {suggestions.length > 0 ? (
            suggestions.map((city, idx) => {
              const isSelected = city.label === selectedCity.label;
              return (
                <Pressable
                  key={city.label}
                  onPress={() => handleSelect(city)}
                  style={[
                    styles.item,
                    idx < suggestions.length - 1 && styles.itemBorder,
                    isSelected && styles.itemSelected,
                  ]}
                >
                  <View>
                    <Text
                      style={[
                        styles.itemTitle,
                        isSelected && styles.itemTitleSelected,
                      ]}
                    >
                      {city.label}
                    </Text>
                    <Text style={styles.itemSub}>
                      Region: {city.region_code}
                    </Text>
                  </View>
                  {isSelected && (
                    <Text style={styles.selectedTag}>Selected</Text>
                  )}
                </Pressable>
              );
            })
          ) : (
            <View style={styles.notFoundBox}>
              <Text style={styles.notFoundTitle}>
                No city found for "{query.trim()}"
              </Text>
              <Text style={styles.notFoundSub}>
                This city isn't supported yet. Pick one of the available cities
                below or check your spelling.
              </Text>
              <Pressable
                style={styles.resetBtn}
                onPress={() => {
                  setQuery("");
                  setIsOpen(true);
                }}
              >
                <Text style={styles.resetBtnText}>Show all available cities</Text>
              </Pressable>
            </View>
          )}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    marginBottom: 8,
    zIndex: 20,
  },
  inputWrap: {
    flexDirection: "row",
    alignItems: "center",
    backgroundColor: "#ffffff",
    borderWidth: 1,
    borderColor: "#cbd5e1",
    borderRadius: 10,
    paddingHorizontal: 12,
  },
  input: {
    flex: 1,
    paddingVertical: 11,
    fontSize: 15,
    color: "#0f172a",
  },
  clearBtn: {
    paddingLeft: 8,
    paddingVertical: 4,
  },
  clearBtnText: {
    fontSize: 15,
    color: "#64748b",
    fontWeight: "600",
  },
  dropdown: {
    marginTop: 6,
    backgroundColor: "#ffffff",
    borderWidth: 1,
    borderColor: "#cbd5e1",
    borderRadius: 12,
    overflow: "hidden",
    elevation: 3,
    shadowColor: "#0f172a",
    shadowOpacity: 0.08,
    shadowRadius: 6,
    shadowOffset: { width: 0, height: 2 },
  },
  item: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: 14,
    paddingVertical: 11,
  },
  itemBorder: {
    borderBottomWidth: 1,
    borderBottomColor: "#f1f5f9",
  },
  itemSelected: {
    backgroundColor: "#f0fdfa",
  },
  itemTitle: {
    fontSize: 14,
    fontWeight: "600",
    color: "#0f172a",
  },
  itemTitleSelected: {
    color: "#0f766e",
  },
  itemSub: {
    fontSize: 11,
    color: "#64748b",
    marginTop: 1,
  },
  selectedTag: {
    fontSize: 11,
    fontWeight: "700",
    color: "#0f766e",
  },
  notFoundBox: {
    padding: 14,
    alignItems: "flex-start",
  },
  notFoundTitle: {
    fontSize: 14,
    fontWeight: "700",
    color: "#991b1b",
    marginBottom: 4,
  },
  notFoundSub: {
    fontSize: 12,
    color: "#475569",
    lineHeight: 17,
    marginBottom: 10,
  },
  resetBtn: {
    backgroundColor: "#e2e8f0",
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: 8,
  },
  resetBtnText: {
    fontSize: 12,
    fontWeight: "600",
    color: "#0f172a",
  },
});