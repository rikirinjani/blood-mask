USE `synthetic`;
CREATE TABLE `settings` (`id` int NOT NULL, `state` enum('new','old') NOT NULL DEFAULT 'new', `label` varchar(20) DEFAULT 'none' COMMENT 'shown to staff', PRIMARY KEY (`id`)) ENGINE=InnoDB;
INSERT INTO `settings` VALUES (1,'old','x'),(2,'new','y');
