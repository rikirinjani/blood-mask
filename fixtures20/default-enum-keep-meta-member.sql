USE `synthetic`;
CREATE TABLE `t` (`c` enum('new','old') DEFAULT 'new') ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
INSERT INTO `t` VALUES ('new');
