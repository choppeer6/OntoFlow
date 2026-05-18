package com.example.demo.rule;

import com.example.demo.domain.Order;
import java.math.BigDecimal;
import org.springframework.stereotype.Component;

@Component
public class RULE_SHIP_001 {

    /**
     * Expression
     * IF destRegion IN ['华东', '华南'] THEN
  IF weight <= 1 THEN 8 ELSE 8 + (weight - 1) * 2
ELSE
  IF weight <= 1 THEN 12 ELSE 12 + (weight - 1) * 3

     */
    public BigDecimal evaluate(Order input) {
        if (input == null) {
            throw new IllegalArgumentException("input must not be null");
        }

        String destRegion = input.getDestRegion(); // 假设 Order 包含 destRegion 字段
        BigDecimal weight = input.getWeight(); // 假设 Order 包含 weight 字段（BigDecimal 类型）

        BigDecimal baseFee;
        if ("华东".equals(destRegion) || "华南".equals(destRegion)) {
            baseFee = new BigDecimal("8");
            if (weight.compareTo(BigDecimal.ONE) <= 0) {
                return baseFee;
            } else {
                BigDecimal extra = weight.subtract(BigDecimal.ONE).multiply(new BigDecimal("2"));
                return baseFee.add(extra);
            }
        } else {
            baseFee = new BigDecimal("12");
            if (weight.compareTo(BigDecimal.ONE) <= 0) {
                return baseFee;
            } else {
                BigDecimal extra = weight.subtract(BigDecimal.ONE).multiply(new BigDecimal("3"));
                return baseFee.add(extra);
            }
        }
    }
}
