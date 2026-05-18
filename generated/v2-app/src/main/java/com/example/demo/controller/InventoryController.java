package com.example.demo.controller;

import com.example.demo.domain.Inventory;
import com.example.demo.repository.InventoryRepository;
import com.example.demo.service.InventoryService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/inventorys")
public class InventoryController {

    @Autowired
    private InventoryRepository repository;
    @Autowired
    private InventoryService service;

    @PostMapping("/{id}/inventory_DeductStock")
    public ResponseEntity<Void> inventory_DeductStock(@PathVariable Long id) {
        Inventory target = repository.findById(id).orElseThrow(() -> new RuntimeException("Inventory not found"));
        service.inventory_DeductStock(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }

    @PostMapping("/{id}/inventory_RestoreStock")
    public ResponseEntity<Void> inventory_RestoreStock(@PathVariable Long id) {
        Inventory target = repository.findById(id).orElseThrow(() -> new RuntimeException("Inventory not found"));
        service.inventory_RestoreStock(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }
}
